/** The reader's navigation data: the twenty ruwāt the picker lists (src/ruwat.ts, from mushaf_core/ruwat.py and
 *  data/readers.yaml), the page each āyah starts on (src/nav.ts, from the page views) and the sūrah search. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { buildRuwat, parseCountNames, parseReadersRuwat, parseRuwatPy, ruwatProblems } from "../src/ruwat.ts";
import { hafsAyat, hafsOf, ownOf, type HafsAyat, ayahIndexProblems, ayahPage, ayahStarts, foldArabic, foldLatin, latinMarks, matchSurahs, carriedWord, foldName, noSuchAyah, placeAsked, surahPlaces, surahOfPage } from "../src/nav.ts";
import type { PageView } from "../src/layout.ts";
import { readerSource } from "./reader_sources.ts";
import { REPO, VIEWS } from "../scripts/node.ts";

const RUWAT_PY = readFileSync(join(REPO, "mushaf_core/ruwat.py"), "utf8");
const READERS = readFileSync(join(REPO, "data/readers.yaml"), "utf8");

test("ruwāt: the twenty once each, in ruwat.py's order, paired, the seven before the three, full Arabic names", () => {
  const rs = buildRuwat(RUWAT_PY, READERS);
  assert.equal(rs.length, 20);
  assert.equal(new Set(rs.map((r) => r.id)).size, 20);
  assert.deepEqual(rs.map((r) => r.id), parseRuwatPy(RUWAT_PY).ruwat);
  assert.equal(rs.filter((r) => r.group === "seven").length, 14);
  // each qāriʾ's two ruwāt are adjacent
  for (let i = 0; i < 20; i += 2) assert.equal(rs[i].qari, rs[i + 1].qari);
  // the Arabic names are data/readers.yaml's and tell apart the two al-Dūrīs
  const ar = Object.fromEntries(rs.map((r) => [r.id, r.ar]));
  const names = parseReadersRuwat(READERS);
  for (const r of rs) assert.ok(names.some(([n, ids]) => n === r.ar && ids.length === 1 && ids[0] === r.id), r.id);
  assert.notEqual(ar.duri_abuamr, ar.duri_kisai);
  assert.equal(new Set(Object.values(ar)).size, 20);
  assert.equal(rs.find((r) => r.id === "warsh")!.full, "Warsh ʿan Nāfiʿ");
  assert.equal(rs.find((r) => r.id === "duri_abuamr")!.full, "al-Dūrī ʿan Abī ʿAmr");
  // the labels are the names the reader's select and page headings always used (mobile/scripts/android.mjs reads them)
  const label = Object.fromEntries(rs.map((r) => [r.id, r.label]));
  assert.deepEqual([label.warsh, label.hafs, label.duri_abuamr, label.duri_kisai, label.khalaf_an_hamzah, label.abul_harith],
    ["Warsh", "Ḥafṣ", "al-Dūrī ʿan Abī ʿAmr", "al-Dūrī ʿan al-Kisāʾī", "Khalaf ʿan Ḥamzah", "Abū al-Ḥārith"]);
});

test("ruwāt: a broken ruwat.py or readers.yaml is refused", () => {
  // a rāwī twice (and so one missing)
  const twice = RUWAT_PY.replace(`"susi"`, `"warsh"`);
  assert.throws(() => buildRuwat(twice, READERS), /warsh is in RUWAT 2 times/);
  // a qāriʾ's pair out of RUWAT's order
  const swapped = RUWAT_PY.replace(`"nafi": ["qalun", "warsh"]`, `"nafi": ["warsh", "qalun"]`);
  assert.throws(() => buildRuwat(swapped, READERS), /not RUWAT in order/);
  // a rāwī with no name of his own in readers.yaml (only the shared bare الدوري left)
  const noName = READERS.replace(/^ {2}الدوري عن الكسائي: \[duri_kisai\]\n/mu, "").replace(/^ {2}دوري الكسائي: \[duri_kisai\]\n/mu, "").replace(/^ {2}دوري علي: \[duri_kisai\]\n/mu, "");
  assert.notEqual(noName, READERS);
  assert.throws(() => buildRuwat(RUWAT_PY, noName), /no name for duri_kisai alone/);
  // SEVEN cutting a qāriʾ in two
  assert.ok(ruwatProblems(parseRuwatPy(RUWAT_PY.replace("RUWAT[:14]", "RUWAT[:13]")), parseReadersRuwat(READERS)).some((p) => p.includes("SEVEN")));
});

test("count names come from counts.py", () => {
  const n = parseCountNames(readFileSync(join(REPO, "mushaf_core/counts.py"), "utf8"));
  assert.ok(n.kufi && n.madani2 && n.madani1 && n.makki);
});

const line = (items: object[]) => ({ n: 1, type: "text" as const, items: items as never });
const w = (slot: string) => ({ t: "word", slot });
const end = (slot: string, n: number) => ({ t: "ayah", slot, n });

test("āyah index: a verse running over a page starts where its first word is", () => {
  const pages: [number, Pick<PageView, "lines">][] = [
    [1, { lines: [line([w("1:1:1"), w("1:1:2"), end("1:1:2", 1), w("1:2:1")])] }],
    [2, { lines: [line([w("1:2:2"), end("1:2:2", 2), w("1:3:1"), end("1:3:1", 3)])] }],
  ];
  const ix = ayahStarts(pages);
  assert.deepEqual(ix, [[1, 1, 2]]);
  assert.equal(ayahPage(ix, 1, 3), 2);
  assert.equal(ayahPage(ix, 1, 4), null);
});

test("āyah index: broken inputs are refused", () => {
  // an āyah end missing: the next one skips a number
  assert.throws(() => ayahStarts([[1, { lines: [line([w("1:1:1"), w("1:2:1"), end("1:2:1", 2)])] }]]), /after 1:0/);
  // pages out of order
  assert.throws(() => ayahStarts([[2, { lines: [] }], [1, { lines: [] }]]), /page order/);
  // words after a sūrah's last āyah end
  assert.throws(() => ayahStarts([[1, { lines: [line([w("1:1:1"), end("1:1:1", 1), w("1:2:1")])] }]]), /after its last āyah end/);
  // an index with a hole and one going backwards
  const bad = Array.from({ length: 114 }, () => [5]);
  bad[1] = [5, 4];
  bad[2] = [6, undefined as never, 7];
  const p = ayahIndexProblems(bad);
  assert.ok(p.some((x) => x.startsWith("2:2 ")), p.join("; "));
  assert.ok(p.some((x) => x.startsWith("3:2 has no page")), p.join("; "));
  assert.deepEqual(ayahIndexProblems(Array.from({ length: 114 }, () => [1])), []);
  // a layout whose pages are not 1-604: from its first to its last
  const other = Array.from({ length: 114 }, () => [848]);
  other[0] = [2];
  assert.deepEqual(ayahIndexProblems(other, 848, 2), []);
  assert.deepEqual(ayahIndexProblems(other), Array.from({ length: 113 }, (_, i) => `${i + 2}:1 has no page`));
  other[0] = [1];
  assert.deepEqual(ayahIndexProblems(other, 848, 2), ["1:1 has no page"]);
});

test("where a count parts from Ḥafṣ's: an āyah's numbers in both", () => {
  // al-Fātiḥah with the basmalah not numbered and 1:7 as two; sūrah 2 with Ḥafṣ's 1 and 2 as one; sūrah 3 as his
  const pages: [number, Pick<PageView, "lines">][] = [[1, { lines: [
    line([w("1:1:1"), w("1:1:4"), w("1:2:1"), end("1:2:4", 1), w("1:7:1"), end("1:7:4", 2), w("1:7:5"), end("1:7:9", 3)]),
    line([w("2:1:1"), w("2:2:1"), end("2:2:7", 1), w("2:3:1"), end("2:3:8", 2), w("3:1:1"), end("3:1:1", 1)]),
  ] }]];
  const h = hafsAyat(pages);
  assert.deepEqual(h, { 1: [[2, 2], [7, 7], [7, 7]], 2: [[1, 2], [3, 3]] });
  assert.deepEqual(hafsOf(h, 2, 1), [1, 2]);
  assert.deepEqual(hafsOf(h, 2, 2), [3, 3]);
  assert.equal(hafsOf(h, 3, 1), null, "the two agree");
  assert.equal(hafsOf(h, 2, 9), null, "no such āyah");
  assert.equal(ownOf(h, 2, 2), 1);
  assert.equal(ownOf(h, 1, 7), 2, "the first of two");
  assert.equal(ownOf(h, 1, 1), null, "the basmalah is no āyah here");
  assert.equal(ownOf(h, 3, 1), 1);
  assert.equal(ownOf(h, 2, 9), null);
});

const pub = join(REPO, "web/public");
test("the published indexes: every āyah of a count in Ḥafṣ's numbers, in order and none left out", { skip: !existsSync(join(pub, "site.json")) }, () => {
  const read = (f: string) => JSON.parse(readFileSync(join(pub, f), "utf8"));
  const site = read("site.json"), files = new Set<string>(Object.values(site.ayat as Record<string, { file: string }>).map((a) => a.file));
  const hafs = read(site.ayat.hafs.file) as { surahs: number[][]; hafs: HafsAyat };
  assert.deepEqual(hafs.hafs, {}, "he counts as himself");
  const faults = (x: { surahs: number[][]; hafs: HafsAyat }) => Object.entries(x.hafs).flatMap(([s, row]) => {
    const his = hafs.surahs[+s - 1].length, own = x.surahs[+s - 1].length, out: string[] = [];
    if (row.length !== own) out.push(`${s}: ${row.length} of ${own} āyāt`);
    if (row[row.length - 1][1] !== his) out.push(`${s} ends at ${row[row.length - 1][1]}, his at ${his}`);
    row.forEach(([a, b], i) => { if (b < a || (i && a !== row[i - 1][1] && a !== row[i - 1][1] + 1)) out.push(`${s}:${i + 1} is ${a}-${b}`); });
    return out;
  }).concat(x.surahs.flatMap((r, i) => (r.length !== hafs.surahs[i].length && !x.hafs[i + 1] ? [`${i + 1} differs and is not there`] : [])));
  assert.ok(files.size > 1);
  for (const f of files) assert.deepEqual(faults(read(f)), [], f);
  const other = read([...files].find((f) => f !== site.ayat.hafs.file)!);
  assert.notDeepEqual(faults({ ...other, hafs: { ...other.hafs, 2: other.hafs[2].slice(1) } }), [], "broken input: an āyah left out");
  assert.notDeepEqual(faults({ ...other, hafs: {} }), [], "broken input: no map");
});

const hafsData = join(REPO, "sources/kfgqpc/mirror/hafs/hafsData_v18.json");
test("āyah index: Ḥafṣ's from the page views is KFGQPC's page for every āyah; Warsh's count differs", { skip: !existsSync(hafsData) || !existsSync(join(VIEWS, "warsh_p604.json")) }, () => {
  const of = (rawi: string) => ayahStarts(Array.from({ length: 604 }, (_, i) => [i + 1, JSON.parse(readFileSync(join(VIEWS, `${rawi}_p${String(i + 1).padStart(3, "0")}.json`), "utf8")) as PageView] as [number, PageView]));
  const hafs = of("hafs"), warsh = of("warsh");
  assert.deepEqual(ayahIndexProblems(hafs), []);
  assert.deepEqual(ayahIndexProblems(warsh), []);
  const kf = JSON.parse(readFileSync(hafsData, "utf8")) as { sora: number; aya_no: number; page: number }[];
  assert.equal(kf.length, hafs.reduce((a, r) => a + r.length, 0));
  assert.deepEqual(kf.filter((a) => ayahPage(hafs, a.sora, a.aya_no) !== a.page), []);
  // al-Baqarah: one āyah fewer in Warsh's count (the views' own numbers, render/numbering.py)
  assert.equal(hafs[1].length - warsh[1].length, 1);
});

test("the sūrah named beside a page is its first word's, though a later one's header is the page's last line", () => {
  // as pages 547 to 549 of the Madinah print: 60 starts on 548 (its header), its words on 549
  const surahs = [{ n: 59, page: 545 }, { n: 60, page: 548 }], begins: (number | null)[] = [];
  begins[546] = 59; begins[547] = 59; begins[548] = 60;
  const named = (b: (number | null)[] | undefined) => [547, 548, 549].map((p) => surahOfPage(surahs, b, p));
  assert.deepEqual(named(begins), [59, 59, 60]);
  assert.deepEqual(named(undefined), [59, 60, 60], "broken input: the old rule, which data without the field still has");
  assert.equal(surahOfPage(surahs, [null], 545), 59, "a page the layout has not");
  assert.match(readerSource(), /surahOfPage\(site\.surahs, site\.pageSurah, page\)/, "the reader asks it");
});

test("the published site tables give every page its first word's sūrah", { skip: !existsSync(join(REPO, "web/public/site.json")) && "nothing published (npm run assets)" }, () => {
  const site = JSON.parse(readFileSync(join(REPO, "web/public/site.json"), "utf8")) as { layouts: { first: number; last: number; base: string }[];
    surahs: { n: number; page: number }[]; pageSurah?: (number | null)[] };
  const unnamed = (begins: (number | null)[]) => Array.from({ length: 604 }, (_, i) => i + 1).filter((p) => !(begins[p - 1]! >= 1 && begins[p - 1]! <= 114));
  assert.deepEqual(unnamed(site.pageSurah ?? []), []);
  assert.deepEqual(unnamed((site.pageSurah ?? []).slice(1)), [604], "broken input: a page left out");
  // page 548: sūrah 59's lines and, last, sūrah 60's header (./mushaf page hafs 548)
  assert.deepEqual([surahOfPage(site.surahs, site.pageSurah, 548), surahOfPage(site.surahs, undefined, 548)], [59, 60]);
});

test("sūrah search: number, Latin name without marks or article, Arabic name without vowels", () => {
  const ss = [
    { n: 2, name: "البَقَرَة", en: "Al-Baqarah", page: 2 }, { n: 3, name: "آل عِمران", en: "Āl-‘Imrān", page: 50 },
    { n: 18, name: "الكَهف", en: "Al-Kahf", page: 293 }, { n: 26, name: "الشُّعَرَاء", en: "Ash-Shu‘arā’", page: 367 },
  ];
  assert.equal(foldLatin("Ash-Shu‘arā’"), "shuara");
  // KFGQPC's ‘ ’ become ʿ ʾ; the search folds either form the same way
  assert.equal(latinMarks("Ash-Shu‘arā’"), "Ash-Shuʿarāʾ");
  assert.equal(latinMarks("Al-Kahf"), "Al-Kahf");
  assert.equal(foldLatin(latinMarks("Āl-‘Imrān")), foldLatin("Āl-‘Imrān"));
  assert.equal(foldArabic("الشُّعَرَاء"), "الشعراء");
  assert.deepEqual(matchSurahs(ss, "18").map((s) => s.n), [18]);
  assert.deepEqual(matchSurahs(ss, "2").map((s) => s.n), [2, 26]);
  assert.deepEqual(matchSurahs(ss, "baqara").map((s) => s.n), [2]);
  assert.deepEqual(matchSurahs(ss, "al-kahf").map((s) => s.n), [18]);
  assert.deepEqual(matchSurahs(ss, "shuara").map((s) => s.n), [26]);
  assert.deepEqual(matchSurahs(ss, "imran").map((s) => s.n), [3]);
  assert.deepEqual(matchSurahs(ss, "بقرة").map((s) => s.n), [2]);
  assert.deepEqual(matchSurahs(ss, "الكهف").map((s) => s.n), [18]);
  assert.deepEqual(matchSurahs(ss, "zzz"), []);
  assert.equal(matchSurahs(ss, " ").length, 4);
});

test("sūrah search: a name typed as it is commonly spelt, and a name that is the query before one that only starts with it", () => {
  const ss = [
    [3, "Āl-ʿImrān"], [4, "An-Nisāʾ"], [9, "At-Taubah"], [18, "Al-Kahf"], [32, "As-Sajdah"], [36, "Yā-Sīn"], [93, "Aḍ-Ḍuḥā"],
    [106, "Quraish"], [110, "An-Naṣr"], [114, "An-Nās"],
  ].map(([n, en]) => ({ n: n as number, name: null, en: en as string, page: 1 }));
  const found = (q: string) => matchSurahs(ss, q).map((s) => s.n);
  assert.deepEqual(found("nas"), [114, 110], "An-Nās before An-Naṣr, which only starts so");
  for (const [q, n] of [["Al Kahf", 18], ["alkahf", 18], ["tawbah", 9], ["at-tawba", 9], ["aal imran", 3], ["ali imran", 3], ["al imran", 3],
    ["quraysh", 106], ["yaseen", 36], ["assajdah", 32], ["ad duha", 93], ["an nisa", 4]] as const)
    assert.equal(found(q)[0], n, q);
  // broken inputs: another name is not found by a near spelling, and the article alone is not every sūrah
  assert.deepEqual(found("tawbat"), []);
  assert.ok(!found("al").includes(114));
  assert.deepEqual(foldName("Āl-ʿImrān"), { bare: "alimran", full: "alimran" }, "Āl is no article");
  assert.equal(foldName("Aḍ-Ḍuḥā").bare, "duha");
});

test("Go to: an āyah the count does not have is told with the sūrah's own number of them", () => {
  const ix = [[1, 1, 2], [2, 3]];
  assert.equal(noSuchAyah(ix, 2, 999), 2);
  assert.equal(noSuchAyah(ix, 2, 0), 2);
  // broken inputs: one that is there, and no index yet
  assert.equal(noSuchAyah(ix, 2, 2), null);
  assert.equal(noSuchAyah(undefined, 2, 999), null);
});

test("the options' filter by a place: an āyah is that one, not those whose number begins with it", () => {
  assert.ok(placeAsked("2:3", "2:3") && placeAsked("2", "2:3") && placeAsked("2:", "2:30"));
  assert.ok(placeAsked("2:4", "2:3", 4), "by the rāwī's own number too");
  // broken inputs
  assert.ok(!placeAsked("2:3", "2:30") && !placeAsked("2:3", "2:37", 36) && !placeAsked("2", "22:1") && !placeAsked("3:3", "2:3"));
});

test("the word the place is carried by: there and back between layouts is the same page, until the reader moves", () => {
  // each layout's pages by their first words: one word is on different pages of the two
  const fifteen = [1, 100, 200], sixteen = [1, 80, 160, 240];
  const page = (firsts: number[], word: number) => firsts.filter((f) => f <= word).length;
  const carried = carriedWord();
  let slot = String(fifteen[2]);
  for (const layout of [sixteen, fifteen, sixteen, fifteen]) {
    carried.opened(slot);
    const first = String(layout[page(layout, +slot) - 1]);
    slot = carried.at(undefined) ?? carried.at(first)!;
    assert.equal(carried.at(first), slot);
  }
  assert.equal(page(fifteen, +slot), 3);
  // broken input: carried by each page's first word, it drifts back
  let drifted = fifteen[2];
  for (const layout of [sixteen, fifteen]) drifted = layout[page(layout, drifted) - 1];
  assert.equal(page(fifteen, drifted), 2);
  // moved on: the new page's first word, and it stays so
  carried.opened("200");
  assert.equal(carried.at("160"), "200");
  assert.equal(carried.at("240"), "240");
  assert.equal(carried.at("160"), "160");
});

test("the choices' filter: a sūrah named in either language is its places; a piece of a name, or of another word, is none", () => {
  const ss = [
    { n: 2, name: "البَقَرَة", en: "Al-Baqarah", page: 2 }, { n: 5, name: "المَائدة", en: "Al-Mā’idah", page: 106 },
    { n: 18, name: "الكَهف", en: "Al-Kahf", page: 293 }, { n: 20, name: "طه", en: "Ṭā-Hā", page: 312 }, { n: 96, name: "العَلَق", en: "Al-‘Alaq", page: 597 },
  ];
  for (const [q, want] of [["kahf", ["18"]], ["al kahf", ["18"]], ["الكهف", ["18"]], ["كهف", ["18"]], ["Baq", ["2"]], ["طه", ["20"]], ["kahf 10", ["18:10"]],
    ["al", []], ["ال", []], ["ah", []], ["قر", []], ["18", []], ["madd", []], ["", []]] as const)
    assert.deepEqual(surahPlaces(ss, q), want, q);
  // broken input: the Go to search, which answers any piece of a name, would take these for sūrahs
  assert.ok(["al", "ال", "ah"].every((q) => matchSurahs(ss, q).length > 0));
});
