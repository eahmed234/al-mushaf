/** The IndoPak script (src/indopak.ts). Over the corpus: every page of every rāwī in the IndoPak
 *  script, and the pages of those two in both (test/corpus.ts, units `indopak`, `lines13`, `lines16`, `lines15` and each `_indopak`). Ḥafṣ's words are held to the text
 *  of an Indo-Pak muṣḥaf (scripts/indopak_text.ts). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { indopakView, moved, ownHamzah, respell, respellWord, unreadOwn, type Around } from "../src/indopak.ts";
import { layoutPage, lineRuns, naturalWidth, verseOf, type Item, type PageView } from "../src/layout.ts";
import { madinaGeometry, textWidthOf } from "../src/justify.ts";
import { INDOPAK, MERGED, Shaper, STACK } from "../src/shape.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { align, compare, hafsWords, linesOf, printWords } from "../scripts/indopak_text.ts";
import { FONT_INDOPAK, loadShaper, loadView, REPO } from "../scripts/node.ts";
import { noFailures, signsOver, total, usable } from "./corpus.ts";
import { pageTest } from "./page_test.ts";
import { inkHeld } from "./registers.ts";
import { checkScript, meeting, piecesOf, scriptCtx, signFault, undrawn, unsigned } from "./indopak_checks.ts";
import { SectionsFailed } from "./sections.ts";

type Word = Extract<Item, { t: "word" }>;
const ctx = await scriptCtx(), { shaper } = ctx;
const words = hafsWords(), print = printWords(words);
const view13 = (rawi: string, page: number): PageView =>
  JSON.parse(readFileSync(join(REPO, `build/indopak13/page/indopak13/${rawi}_p${String(page).padStart(3, "0")}.json`), "utf8"));
const wordAt = (v: PageView, slot: string): Word => {
  for (const l of v.lines) if (l.type === "text") for (const it of l.items) if (it.t === "word" && it.slot === slot) return it;
  throw new Error(`${slot} is not on the page`);
};

/** Ḥafṣ's words of the same letters whose marks are not the Indo-Pak text's, by the reason. */
const OTHERWISE: Record<string, string> = {
  "the text puts the small mīm of a tanwīn with kasrah over the letter in these and under it in the rest":
    "2:265:12 4:41:6 4:90:5 6:100:9 11:27:26 13:10:11 13:33:6 18:15:10 18:76:5 22:5:68 23:18:11 24:6:13 40:17:4 41:44:29 43:67:2 50:7:10 50:27:9 52:21:16 " +
    "54:33:3 54:50:5 55:54:3 57:9:6 67:19:14 70:11:8",
  "the text has no shaddah where a nūn or a tāʾ is merged into the letter, as it has everywhere else": "2:208:8 2:231:11 2:231:26 3:24:10 3:130:9 39:56:7 82:14:1",
  "the text joins the word to one it has a sign to stop on": "17:108:1 19:58:29 30:54:18 32:15:10 38:24:32 41:44:10 45:9:6 25:59:1",
  "the word as joined, where the text has a sign to stop or not to, or the other way": "16:121:2 6:46:16 25:58:13 45:9:5 84:15:1 28:35:11",
  "two words in the text": "15:7:1 27:20:4 36:22:1",
  "Ḥafṣ has two readings, and the text the other": "30:54:5 30:54:10 30:54:17 52:37:7 88:22:3",
  "the text names the sakt with another sign, or not at all": "18:1:11 36:52:6 69:28:4 75:27:2 83:14:2",
  "a sign of the rāwī's that the text has none for (imālah, tas-hīl, ishmām)": "11:41:6 12:11:6 41:44:9",
  "the text has no small zero on an alif that is not read, as it has everywhere else": "2:237:18 27:92:2",
  "the vowel of the opening letter joined to the next word": "3:1:1",
  "another seat for the hamzah, or none": "4:92:8 4:92:12",
  "one way of writing in the text alone": "2:72:4 5:28:1 27:21:5 30:45:5 68:6:1",
};

test("Ḥafṣ's words in the IndoPak script are the Indo-Pak text's, but where each is named", (t) => {
  const c = compare(words, print), named = new Map(Object.entries(OTHERWISE).flatMap(([why, slots]) => slots.split(" ").map((s): [string, string] => [s, why])));
  assert.deepEqual(c.marks.filter((m) => !named.has(m.slot)), [], "words with other marks and no reason");
  assert.deepEqual([...named.keys()].filter((s) => !c.marks.some((m) => m.slot === s)), [], "named, and the same");
  assert.equal(c.same + c.letters.length + c.marks.length, words.size);
  assert.ok(c.letters.length < 1800, `${c.letters.length} words of other letters`);
  t.diagnostic(`${c.same} words the same, ${c.letters.length} of other letters (the rāwī's rasm is kept), ${c.marks.length} with other marks`);
});

test("the comparison sees a rule that is left out, and a word out of its place", () => {
  // broken input: every word spelt as if read alone (no merging into the next word, no small nūn)
  const alone = compare(words, print, (text) => respell(text));
  assert.ok(alone.marks.length > 5000, `${alone.marks.length}`);
  // broken input: the text without one of its words
  const lines = linesOf(readFileSync(join(REPO, "sources/digitalkhatt/digitalkhatt-js-d562f16/quran_text_indopak_15.ts"), "utf8"));
  assert.throws(() => align([...lines.slice(0, 40), lines[40].split(" ").slice(1).join(" "), ...lines.slice(41)], words), /has another word there|ran out/);
  assert.throws(() => linesOf("let quranText = [['a'"), /does not end/);
});

pageTest("every page of every rāwī in the IndoPak script: his own letters, signs that the script has, none on another", async (t) => {
  const r = await usable("indopak");
  noFailures(r, "rasm", "own_signs", "clusters", "meets", "drawn", "signs_after");
  t.diagnostic(`${r.items} pages, ${total(r, (c) => c.script.words)} words, ${total(r, (c) => c.script.signs)} of them with a sign of another reading`);
});

pageTest("every page of every rāwī in the IndoPak script is laid out as in the other: colours, bars, signs, lines that do not touch", async (t) => {
  const r = await usable("indopak");
  noFailures(r, "layout", "words", "clear", "bars", "over", "line_end", "bars_off", "ayah", "signs", "schema5", "verseOf", "fontblock");
  t.diagnostic(`${total(r, (c) => c.views.ranges)} mark ranges, ${total(r, (c) => c.views.shifted)} pages with a line moved`);
});

pageTest("every page (indopak): each sign over a letter once, over its word, clear of the line's ink", async (t) => t.diagnostic(`${await signsOver("indopak")} signs`));

test("the script's checks see a letter changed, a sign of the engine's, signs that never stand together, a sign on another", () => {
  const engine = loadView("hafs", 3), good = indopakView(engine), slot = "2:6:2";
  const failsOf = (change: (it: Word) => Word): string[] => {
    const v = { ...good, lines: good.lines.map((l) => (l.type === "text" ? { ...l, items: l.items.map((it) => (it.t === "word" && it.slot === slot ? change(it) : it)) } : l)) };
    try { checkScript(ctx, engine, v); return []; } catch (e) { assert.ok(e instanceof SectionsFailed); return e.fails.map((f) => f.split(":")[0]); }
  };
  const text = (f: (t: string) => string) => (it: Word): Word => (it.text != null ? { ...it, text: f(it.text) } : { ...it, hafs: f(it.hafs!) });
  assert.deepEqual(failsOf((it) => it), []);
  assert.deepEqual(failsOf(text((t) => t.replace("ذ", "د"))), ["rasm"]);
  assert.ok(failsOf(text((t) => t.replace("\u0652", "\u06e1"))).includes("own_signs"));
  assert.deepEqual(failsOf(text((t) => t.replace("\u064e", "\u064e\u0650"))), ["clusters"]);
  // broken input: the drawn signs, an imālah's dot and a tas-hīl's diamond, set on the middle of their word's last letter
  for (const [rawi, page, slot] of [["warsh", 3, "2:7:8"], ["bazzi", 3, "2:6:6"]] as const) {
    const w = wordAt(indopakView(loadView(rawi, page)), slot), ps = piecesOf(shaper, w);
    const mid = (g: number) => { const [a, b, c, d] = shaper.inkBounds(g); return [(a + c) / 2, (b + d) / 2]; };
    const l = ps.find((p) => p.g < 0x10000 && !p.over)!;
    assert.ok(ps.some((p) => p.g >= 0x10000), slot);
    assert.equal(meeting(shaper, w), null, slot);
    assert.notEqual(meeting(shaper, w, ps.map((p) => (p.g < 0x10000 ? p : { ...p, x: l.x + mid(l.g)[0] - mid(p.g)[0], y: l.y + mid(l.g)[1] - mid(p.g)[1] }))), null, slot);
  }
});

/** What is wrong with how the small sīn below the ṣād of Ḥafṣ's 52:37:7 is drawn, or null: the font has no such sign. */
function lowSin(s: Shaper): string | null {
  const w = { t: "word", slot: "52:37:7", text: respell("ٱلۡمُصَۣيۡطِرُونَ").text } as Word, cps = Array.from(w.text!);
  const ps = piecesOf(s, w), sin = ps.find((p) => cps[p.ch] === "\u06e3")!;
  if (ps.some((p) => p.g === 0)) return "a missing glyph";
  const ink = (p: typeof sin) => { const [a, b, c, d] = s.inkBounds(p.g); return [p.x + a, p.y + b, p.x + c, p.y + d]; };
  const sad = ink(ps.find((p) => cps[p.ch] === "ص" && p.g !== sin.g)!), at = ink(sin);
  if (at[3] > 40 || at[2] < sad[0] || at[0] > sad[2]) return `not below the ṣād: ${at.map(Math.round)} of ${sad.map(Math.round)}`;
  return meeting(s, w, ps) ?? undrawn(s, w);
}

test("the small sīn below a ṣād, which the font lacks, is drawn under it from the font's sīn", async () => {
  assert.equal(lowSin(shaper), null);
  // broken input: the font's configuration without that sign
  const { [0x06e3]: _, ...others } = INDOPAK.standIn!;
  assert.equal(lowSin(await Shaper.load(readFileSync(FONT_INDOPAK), { ...INDOPAK, standIn: others })), "a missing glyph");
});

test("a dagger alif stands over the shaddah of a letter with the imālah's dot, as over that of one without it", () => {
  const w = wordAt(indopakView(loadView("khalaf_an_hamzah", 436)), "35:18:28"), cps = Array.from(w.text!);
  assert.ok(cps.join("").includes("\u0651\u065c\u0670"), w.text!);
  const at = (it: Word, c: string) => { const t = Array.from(it.text!); return piecesOf(shaper, it).find((p) => t[p.ch] === c)!; };
  const plain = { ...w, text: w.text!.replace("\u065c", "") };   // (the word as Ḥafṣ's page has it)
  assert.equal(at(w, "\u0670").y, at(plain, "\u0670").y);
  assert.equal(meeting(shaper, w), null);
  // broken input: where the font sets it with the dot between the two
  STACK.on = false;
  try { assert.match(meeting(shaper, w) ?? "", /lies on/); } finally { STACK.on = true; }
});

test("the maddah of a small yāʾ on a kashida is kept on the standing kasrah it is written as (al-Sūsī's 2:125:10)", () => {
  const word = (text: string, maddB: [number, number][]) => ({ t: "word", slot: "2:125:10", text, maddB }) as unknown as Word;
  const t = "إِبۡرَٰهِـ\u06e7\u0653م", spelt = respellWord(word(t, [[9, 12]]), { before: null, after: "مُّصَلّٗى", begins: false, stops: false });
  assert.ok(spelt.text!.includes("\u0656\u0653") || spelt.text!.includes("\u0656\u089c"), spelt.text!);
  assert.equal(unsigned(spelt), null);
  // broken input: the maddah lost in the spelling; and a word's last letter is asked where no pause sign is on it
  assert.match(unsigned({ ...spelt, text: spelt.text!.replace(/[\u0653\u089c]/u, "") }) ?? "", /no maddah/);
  assert.match(unsigned(word("بِهٖ", [[2, 4]])) ?? "", /no maddah/);
  assert.equal(unsigned(word("بِهٖ", [[2, 4]]), true), null);
});

test("a tas-hīl dot over a small alif is drawn as the dot, not as the sukūn it is shaped as", () => {
  for (const rawi of ["qalun", "ibn_jammaz"]) {
    const w = wordAt(indopakView(loadView(rawi, 132)), "6:40:2");
    assert.ok(w.text!.includes("\u06ec\u0670"), w.text!);
    assert.equal(undrawn(shaper, w), null);
    assert.equal(meeting(shaper, w), null);
    // broken input: the two marks are one cluster to HarfBuzz, the small alif's
    MERGED.on = false;
    try { assert.match(undrawn(shaper, w) ?? "", /U\+06ec/); } finally { MERGED.on = true; }
  }
});

test("a stop on a hamzah read as its alif: the maddah stays with its length, and the seat has no sign", () => {
  const at = (t: string, madd: boolean) => respell(t, { before: null, after: null, begins: true, stops: true, madd }).text;
  const maddah = /[\u0653\u089c]/u;
  // (the joined text, its stop with madd, with qaṣr: 35:28:13, 10:15:24, and a hamzah with no seat)
  for (const [joined, long, short] of [["ٱلۡعُلَمَٰٓؤُاْ", "ٱلۡعُلَمَٰٓوْاْ", "ٱلۡعُلَمَٰوْاْ"], ["تِلۡقَآيِٕ", "تِلۡقَآيْ", "تِلۡقَايْ"], ["ٱلسَّمَآءِ", "ٱلسَّمَآ", "ٱلسَّمَا"]]) {
    assert.ok(ownHamzah(joined), joined);
    assert.match(at(long, true), maddah, long);
    assert.doesNotMatch(at(short, true), maddah, short);
    assert.doesNotMatch(at(long, true), /[وي]\u0652/u, long);
  }
  // broken input: without word of its hamzah it is written like a munfaṣil's, the madd and the qaṣr alike
  for (const [long, short] of [["ٱلۡعُلَمَٰٓوْاْ", "ٱلۡعُلَمَٰوْاْ"], ["ٱلسَّمَآ", "ٱلسَّمَا"]].map((x) => x.map((t) => t.replaceAll("\u0622", "\u0627\u0653"))))
    assert.equal(at(long, false), at(short, false));
  // the munfaṣil's hamzah is the next word's: its maddah goes at the stop
  assert.ok(!ownHamzah("قَالُوٓاْ") && !ownHamzah("بِمَآ") && !ownHamzah(undefined));
});

test("a word written with its pause sign in it keeps its own signs in their places: the card's word is the page's", () => {
  const card = (t: string, madd = false) => respell(t, { before: null, after: null, begins: true, stops: true, madd }).text;
  // Hishām's stop on 11:20:14, the hamzah read as an alif with madd, and the sign to stop there after it: the maddah is the alif's
  assert.match(card("أَوۡلِيَا\u0653\u06d8", true), /\u0627\u089c\u06d8$/u);
  // a yāʾ read as an alif, tilted (Abū al-Ḥārith's 2:81:1): its dagger alif is over the lām, sign or no sign
  assert.equal(card("بَلَ\u065cىٰ\u06da"), card("بَلَ\u065cىٰ") + "\u06da");
  // the sajdah's sign too, and a sign inside the text
  assert.equal(card("يَسۡجُدُونَ\u06e9"), card("يَسۡجُدُونَ") + "\u06e9");
  const word = { t: "word", slot: "11:20:14", text: "أَوۡلِيَا\u0653", pause: { mark: "\u06d8", at: 10 } } as Word;
  assert.equal(signFault(word), null);
  assert.equal(signFault({ ...word, pause: undefined }), null);
  // broken input: the sign left among the letter's own, before its maddah (how the card wrote it)
  const among = (t: string, a: Around) => respell(t, a).text.replace(/([\u0653\u089c])(\u06d8)$/u, "$2$1");
  assert.match(signFault(word, among) ?? "", /^with its sign written in it is .* 6d8 89c, and the page's word is .* 89c 6d8$/);
});

test("a letter that the rāwī does not read and Ḥafṣ does has the small zero; one that neither reads stays bare", () => {
  const joined: Around = { before: null, after: "قُرَيۡشٍ", begins: true, stops: false };
  // Abū Jaʿfar's 106:1:1: the alif whose hamzah he drops
  const his = { t: "word", slot: "106:1:1", text: "لِا\u0652يلَٰفِ", hafs: "لِإِيلَٰفِ", farsh: true, diff: [[2, 4]] } as Word;
  assert.deepEqual(unreadOwn(his), [3]);
  assert.match(respellWord(his, joined).text!, /^لِا\u06dfي\u0652/u);
  assert.doesNotMatch(respellWord(his, joined).hafs!, /\u06df/u);
  // the card writes it from the text alone, with the same word of its zeros
  assert.equal(respell(his.text!, { ...joined, zeros: unreadOwn(his) }).text, respellWord(his, joined).text);
  // broken input: no word of which letters differ, and the alif is bare as it was
  assert.deepEqual(unreadOwn({ ...his, diff: undefined }), []);
  assert.match(respellWord({ ...his, diff: undefined }, joined).text!, /^لِاي\u0652/u);
  // an alif that Ḥafṣ leaves unread too, in a word that differs elsewhere (4:135:29: the last letter of both), and a word of his own
  assert.deepEqual(unreadOwn({ t: "word", slot: "4:135:29", text: "تَلُوٓا\u0652", hafs: "تَلۡوُۥٓا\u0652", farsh: true, diff: [[0, 7]] } as Word), []);
  assert.deepEqual(unreadOwn({ t: "word", slot: "2:11:8", text: "قَالُوٓا\u0652", hafs: "قَالُوٓا\u0652" } as Word), []);
  // one he has more of than Ḥafṣ, at the word's end (22:23:19, read with kasr)
  assert.deepEqual(unreadOwn({ t: "word", slot: "22:23:19", text: "وَلُؤۡلُؤٖا\u0652", hafs: "وَلُؤۡلُؤٗا", farsh: true, diff: [[8, 12]] } as Word), [11]);
});

test("a word is spelt by what is read beside it", () => {
  const joined = (before: string | null, after: string | null): Around => ({ before, after, begins: before === null, stops: after === null });
  const cps = (s: string) => Array.from(s, (c) => c.codePointAt(0));
  const [min, wa, al] = [words.get("2:8:3")!, words.get("2:8:4")!, words.get("2:8:2")!];
  // hamzat al-waṣl has a vowel where the word is begun on, and none in the middle
  assert.equal(cps(respell(al).text)[1], 0x064e);
  assert.notEqual(cps(respell(al, joined(min, wa)).text)[1], 0x064e);
  // a page's first and last word, by the words beside the page
  const v = loadView("hafs", 3), texts = (x: PageView) => x.lines.flatMap((l) => (l.type === "text" ? l.items.filter((i): i is Word => i.t === "word").map((i) => i.text ?? i.hafs) : []));
  const slots = v.lines.flatMap((l) => (l.type === "text" ? l.items.filter((i): i is Word => i.t === "word").map((i) => i.slot) : []));
  assert.deepEqual(texts(indopakView(v)), texts(indopakView(v, {})));
  // stopping on a word (here one whose nūn is merged into the next) changes that word or the next, and no other
  const k = slots.indexOf("2:8:3"), was = texts(indopakView(v)), now = texts(indopakView(v, { stops: new Map([["2:8:3", undefined]]) }));
  const changed = was.flatMap((x, i) => (x === now[i] ? [] : [i]));
  assert.ok(changed.length > 0 && changed.every((i) => i === k || i === k + 1), JSON.stringify(changed));
});

test("moved: a rule's letters are found again in the respelt word", () => {
  // three letters; the second is not written, the third became two
  const src = [[0], [2], [], [2]];
  assert.deepEqual(moved([[0, 1]], src), [[0, 1]]);
  assert.deepEqual(moved([[2, 3]], src), [[1, 4]]);
  assert.deepEqual(moved([[1, 2]], src), [[0, 1]]);   // the letter that is gone gives its place to the one before
  assert.deepEqual(moved([[0, 3]], src), [[0, 4]]);
  assert.deepEqual(moved([[3, 4], [0, 1]], [[0], [1], [2], [3]]), [[0, 1], [3, 4]]);   // ranges in any order
});

test("the view in the IndoPak script names its font, and the other font refuses it", async () => {
  const v = indopakView(loadView("hafs", 3)), opt = { style: SLICE_STYLE, geometry: madinaGeometry(1040, shaper.upem) };
  assert.equal(v.font.sha256, INDOPAK.sha256);
  assert.deepEqual(layoutPage(shaper, v, opt).warnings, []);
  assert.ok(layoutPage(await loadShaper(), v, opt).warnings.some((w) => w.startsWith("font:")));
});

test("verseOf: the first āyah of a sūrah that does not end on its page", () => {
  const v = view13("hafs", 355);
  assert.equal(verseOf(v, "14:1:1"), 1);
  // broken input: the same page without the sūrah's first word
  assert.equal(verseOf({ lines: v.lines.map((l) => (l.type === "text" ? { ...l, items: l.items.filter((i) => i.slot !== "14:1:1") } : l)) }, "14:1:2"), null);
});

test("no line of the 13-line pages is stretched: the print centres a short one, and the layout file has its width", () => {
  const space = shaper.shapeWord(" ").advance;
  /** The lines whose words fill less than 0.6 of the line's own width, as page:line. */
  const loose = (v: PageView) => v.lines.flatMap((l) =>
    l.type === "text" && naturalWidth(lineRuns(shaper, l), space) < 0.6 * textWidthOf("indopak13") * (l.width ?? 1) ? [`${v.page}:${l.n}`] : []);
  const found: string[] = [];
  for (let p = 2; p <= 848; p++) found.push(...loose(indopakView(view13("hafs", p))));
  assert.deepEqual(found, []);
  // broken input: the two words that end sūrah 47, without their width
  const v = view13("hafs", 710);
  assert.deepEqual(loose(indopakView({ ...v, lines: v.lines.map((l) => (l.n === 2 ? { ...l, width: undefined } : l)) } as PageView)), ["710:2"]);
});

test("where the lengths are shown every maddah is the one form, and a word's signs are all kept", () => {
  const long = /\u089c/u, v = loadView("hafs", 3), texts = (x: PageView) => x.lines.flatMap((l) => (l.type === "text" ? l.items.map((i) => ("text" in i && i.text) || "") : [])).join(" ");
  assert.match(texts(indopakView(v)), long);   // (the script's own two forms)
  assert.doesNotMatch(texts(indopakView(v, { lengths: true })), long);
  // a word with two maddahs, its ranges out of order as the madd data gives them: both are found
  const w = wordAt(loadView("hafs", 13), "2:85:3"), at = Array.from(w.text!).flatMap((c, i) => (c === "\u0653" ? [i] : []));
  assert.equal(at.length, 2);
  const put = (x: PageView) => ({ ...x, lines: x.lines.map((l) => (l.type === "text" ? { ...l, items: l.items.map((i) => (i.t === "word" && i.slot === "2:85:3" ? { ...i, maddB: [[at[1], at[1] + 1], [at[0], at[0] + 1]] as [number, number][] } : i)) } : l)) });
  assert.equal(wordAt(indopakView(put(loadView("hafs", 13)), { lengths: true }), "2:85:3").maddB?.length, 2);
});

for (const id of ["indopak"])
  pageTest(`every page (${id}): no two inks of different runs touch but where ink_open.json has it`, async (t) => t.diagnostic(`${await inkHeld(id)} places`));
