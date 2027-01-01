/** Going to a place: the page each āyah starts on in a rāwī's own numbering (built by scripts/assets.mjs from the
 *  packs' default views, one file per numbering in use) and the sūrah search of the Go to sheet. Knows no count: the
 *  numbers are the views' `ayah` items (render/numbering.py). */
import type { PageView } from "./layout.ts";

/** `[surah - 1][ayah - 1]` → the page the āyah starts on. */
export type AyahIndex = number[][];
/** Per sūrah (its number a key) that this numbering divides otherwise than Ḥafṣ's: for each of its āyāt, Ḥafṣ's āyah of its first word
 *  and of its last. A sūrah that is not there is divided as his. */
export type HafsAyat = Record<string, [first: number, last: number][]>;

/** The page each āyah starts on, from the page views in page order: a word belongs to the verse after the last āyah
 *  end of its sūrah. Throws where an āyah end does not follow the one before it (a number skipped or repeated). */
export function ayahStarts(pages: Iterable<[page: number, view: Pick<PageView, "lines">]>): AyahIndex {
  const ix: AyahIndex = [], ended: number[] = [];
  let lastPage = 0;
  for (const [page, v] of pages) {
    if (page <= lastPage) throw new Error(`page ${page} after page ${lastPage}: the views must come in page order`);
    lastPage = page;
    for (const ln of v.lines) {
      if (ln.type !== "text") continue;
      for (const it of ln.items) {
        const s = +it.slot.split(":")[0];
        if (!(s >= 1 && s <= 114)) continue;
        if (it.t === "word") {
          const a = (ended[s] ?? 0) + 1, row = (ix[s - 1] ??= []);
          if (row[a - 1] === undefined) row[a - 1] = page;
        } else if (it.t === "ayah") {
          const want = (ended[s] ?? 0) + 1;
          if (it.n !== want) throw new Error(`p${page}: āyah end ${s}:${it.n} after ${s}:${want - 1}`);
          ended[s] = it.n;
        }
      }
    }
  }
  for (let s = 1; s <= ix.length; s++) {
    const row = ix[s - 1] ?? [];
    if (row.length !== (ended[s] ?? 0)) throw new Error(`sūrah ${s}: words after its last āyah end (${ended[s] ?? 0})`);
  }
  return ix;
}

/** Where a numbering parts from Ḥafṣ's, read off the slots of the same pages, which are numbered as he counts: an āyah's first word
 *  and its end sign's. The basmalah of al-Fātiḥah is drawn for every rāwī, before a first āyah it is no part of where a count does not
 *  number it: that āyah begins at Ḥafṣ's second. */
export function hafsAyat(pages: Iterable<[page: number, view: Pick<PageView, "lines">]>): HafsAyat {
  const all: HafsAyat = {}, of = (slot: string) => slot.split(":").map((x) => parseInt(x, 10));
  let first: number | null = null;
  for (const [, v] of pages) for (const ln of v.lines) {
    if (ln.type !== "text") continue;
    for (const it of ln.items) {
      const [s, a] = of(it.slot);
      if (!(s >= 1 && s <= 114)) continue;
      if (it.t === "word") first ??= a;
      else if (it.t === "ayah" && first !== null) { (all[s] ??= []).push([s === 1 && first === 1 && a > 1 ? 2 : first, a]); first = null; }
    }
  }
  return Object.fromEntries(Object.entries(all).filter(([, row]) => row.some(([a, b], i) => a !== i + 1 || b !== i + 1)));
}
/** Ḥafṣ's āyah for one of this numbering, or his first and last where it is more than one; null where the two agree. */
export function hafsOf(h: HafsAyat, surah: number, ayah: number): [number, number] | null {
  const x = h[surah]?.[ayah - 1];
  return x && (x[0] !== ayah || x[1] !== ayah) ? x : null;
}
/** The āyah of this numbering that Ḥafṣ's begins in. */
export function ownOf(h: HafsAyat, surah: number, hafs: number): number | null {
  const row = h[surah];
  if (!row) return hafs;
  const i = row.findIndex(([a, b]) => a <= hafs && hafs <= b);
  return i < 0 ? null : i + 1;
}

/** What is wrong with an index: not 114 sūrahs, an āyah with no page, a page going backwards or outside the layout's
 *  `firstPage` to `lastPage` (the Madinah print's 1-604). */
export function ayahIndexProblems(ix: AyahIndex, lastPage = 604, firstPage = 1): string[] {
  const p: string[] = [];
  if (ix.length !== 114) p.push(`${ix.length} sūrahs, not 114`);
  let prev = firstPage;
  for (let s = 0; s < ix.length; s++) {
    const row = ix[s];
    if (!row?.length) { p.push(`sūrah ${s + 1} has no āyah`); continue; }
    for (let a = 0; a < row.length; a++) {
      const pg = row[a];
      if (!Number.isInteger(pg) || pg < firstPage || pg > lastPage) p.push(`${s + 1}:${a + 1} has no page`);
      else if (pg < prev) p.push(`${s + 1}:${a + 1} is on page ${pg}, before ${prev}`);
      else prev = pg;
    }
  }
  return p;
}

/** The page an āyah starts on, or null outside the index. */
export const ayahPage = (ix: AyahIndex, surah: number, ayah: number): number | null => ix[surah - 1]?.[ayah - 1] ?? null;
/** Of an āyah asked for that the count does not have: how many the sūrah has. Null: it has it, or the index is not in. */
export const noSuchAyah = (ix: AyahIndex | undefined, surah: number, ayah: number): number | null =>
  !ix || ayahPage(ix, surah, ayah) !== null ? null : ix[surah - 1]?.length ?? 0;

/** Whether a place typed into the options' filter ("2", "2:", "2:3") is that of an option at `at` (sūrah:āyah as Ḥafṣ
 *  counts; `verse`: the rāwī's own number there). A sūrah alone is every āyah of it; an āyah is that one, not 30 or 37. */
export function placeAsked(q: string, at: string, verse: number | string | null = null): boolean {
  const [s, a = ""] = at.split(":"), [qs, qa] = q.split(":");
  return s === qs && (!qa || a === qa || (verse !== null && String(verse) === qa));
}

/** The word the reader's place is carried by. The same word is on another page of another layout, and that page begins
 *  with an earlier word: carrying the first word of each page shown would drift back a page every time the layout changed
 *  there and back. So the word the place was opened by is kept until the reader moves: until what is shown begins
 *  elsewhere. */
export function carriedWord() {
  let word: string | null = null, seen: string | null = null;
  return {
    /** The place was opened by this word (null: by a page). */
    opened(slot: string | null) { word = slot; seen = null; },
    /** What to keep the place by, `first` being where what is shown begins (undefined: not known yet). */
    at(first: string | undefined): string | undefined {
      if (word === null || first === undefined) return first;
      seen ??= first;
      if (first === seen) return word;
      word = null;
      return first;
    },
  };
}

// --- the sūrah search -----------------------------------------------------------------------------------------

/** KFGQPC's Latin sūrah names write ʿayn as ‘ (U+2018) and hamzah as ’ (U+2019): "Āl-‘Imrān", "An-Nisā’". The app
 *  writes them ʿ (U+02BF) and ʾ (U+02BE). Checked over all 114 names (2026-12-07): every ‘ is an ʿayn and every ’ a
 *  hamzah (17 and 8 names), so the swap is one to one. Any other quote-like mark is left and reported by the caller. */
export function latinMarks(s: string): string {
  return s.replace(/‘/g, "ʿ").replace(/’/g, "ʾ");
}

/** A Latin name folded for search: no diacritics, no ʿ ʾ ’ ‘ marks, no leading article (al-, an-, ash-, …), no hyphens
 *  or spaces, lower case. "Āl-‘Imrān" → "alimran"; "An-Nisā’" → "nisa". */
export function foldLatin(s: string): string {
  return s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/[ʿʾ'’‘`]/g, "")
    .replace(/^a(?:l|n|r|s|t|z|d|sh|dh|th)-(?=.)/, "").replace(/[\s-]+/g, "");
}

/** The article as it is written before a name: al-, or its lām taken into the next letter (an-, ash-, aḍ-, …). "Āl" (a
 *  family) is not it: the long mark keeps it from matching. */
const ARTICLE = /^a(?:l|n|r|s|t|z|d|sh|dh|th)\p{M}*[\s-]+(?=.)/u;

/** A Latin sūrah name, or what is typed for one, as the search compares them, so that the common spellings meet: no marks,
 *  no spaces or hyphens, a long vowel written once (aa, ee, oo), au and ai for aw and ay. `bare` is without the article,
 *  `full` with it (for one typed as one word, "alkahf"). */
export function foldName(s: string): { bare: string; full: string } {
  const low = s.normalize("NFD").toLowerCase();
  const fold = (x: string) => x.replace(/\p{M}/gu, "").replace(/[ʿʾ'’‘`]/g, "").replace(/[\s-]+/g, "")
    .replace(/ee/g, "i").replace(/oo/g, "u").replace(/([aiu])\1+/g, "$1").replace(/aw/g, "au").replace(/ay/g, "ai");
  return { bare: fold(low.replace(ARTICLE, "")), full: fold(low) };
}

/** An Arabic name folded for search: no vowel or Qurʾānic marks, no tatweel, the alif forms as bare alif. */
export function foldArabic(s: string): string {
  return s.replace(/[ؐ-ًؚ-ٰٟۖ-ۭـ]/g, "").replace(/[أإآٱ]/g, "ا").replace(/ى/g, "ي").replace(/\s+/g, "");
}

/** Digits as a phone's Arabic keyboard types them, in Latin. */
export const latinDigits = (s: string): string =>
  s.replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x660)).replace(/[۰-۹]/g, (d) => String(d.charCodeAt(0) - 0x6f0));

/** The page a query of Go to's search asks for: a number alone, or one after the word for a page (`words`, in either language;
 *  never the letter "ص", which is a sūrah's name). `named`: the word was typed, so a page is all that is asked for. */
export function pageAsked(query: string, words: readonly string[]): { page: number; named: boolean } | null {
  const m = /^(\D*?)\s*(\d+)$/.exec(latinDigits(query).trim().toLowerCase());
  if (!m || (m[1] && !words.includes(m[1]))) return null;
  return { page: Number(m[2]), named: !!m[1] };
}

/** A query's sūrah and the āyah after it: "2:255", "2 255", "Kahf 10", "٢:٢٥٥". `ayah` null: it names a sūrah alone ("2:",
 *  half typed, too). */
export function splitQuery(query: string): { surah: string; ayah: number | null } {
  const q = latinDigits(query).trim(), m = /^(.*?[^\s:.,،/-])(?:\s*[:.,،/-]\s*|\s+)(\d+)$/u.exec(q);
  if (m) return { surah: m[1], ayah: +m[2] };
  return { surah: q.replace(/(\d)\s*[:.,،/-]$/u, "$1"), ayah: null };
}

export interface SurahRow { n: number; name: string | null; en?: string | null; page: number }

/** The sūrah a page is named after beside its text: the one its first word is in (`begins`, the site table's `pageSurah`, page 1
 *  first), as the drawn page's head has it. Without it (a copy of the data from before) the last sūrah that starts on or before
 *  the page, which names a page whose last line is a sūrah's header after the sūrah still to come. */
export function surahOfPage(surahs: readonly Pick<SurahRow, "n" | "page">[], begins: readonly (number | null)[] | undefined, page: number): number {
  return begins?.[page - 1] ?? [...surahs].reverse().find((s) => s.page <= page)?.n ?? 1;
}

/** The sūrahs a query matches, best first: a number (the sūrah itself, then those whose number starts with it), else
 *  the Latin or Arabic name containing the query (folded): a name that is the query first, then those that start with
 *  it, then the rest. Empty query: all. An āyah after
 *  the sūrah (`splitQuery`) is not part of its name; with one, a number is that sūrah's alone. */
export function matchSurahs<T extends SurahRow>(surahs: T[], query: string): T[] {
  const { surah: q, ayah } = splitQuery(query);
  if (!q) return surahs;
  if (/^\d+$/.test(q)) {
    const exact = surahs.filter((s) => String(s.n) === q);
    return ayah !== null ? exact : [...exact, ...surahs.filter((s) => String(s.n) !== q && String(s.n).startsWith(q))];
  }
  const score = nameScore(q);
  return surahs.map((s) => [s, score(s)] as const).filter(([, k]) => k >= 0).sort((x, y) => x[1] - y[1]).map(([s]) => s);
}

/** How well a name typed, in either language, fits a sūrah's: 0 it is the name, 1 the name begins with it, 2 the name holds
 *  it; -1 it does not. */
function nameScore(q: string): (s: SurahRow) => number {
  const ql = foldName(q), qa = foldArabic(q);
  // (the name with its article answers only a query long enough to hold some of the name: "al" is not every sūrah)
  const long = ql.full.length > 3;
  return (s) => {
    const l = s.en ? foldName(s.en) : null, a = s.name ? foldArabic(s.name) : "", a2 = a.replace(/^ال/, "");
    if ((ql.bare && l?.bare === ql.bare) || (long && l?.full === ql.full) || (qa && (a === qa || a2 === qa))) return 0;
    if (l && ql.bare && (l.bare.startsWith(ql.bare) || (long && l.full.startsWith(ql.full)))) return 1;
    if (qa && (a.startsWith(qa) || a2.startsWith(qa))) return 1;
    if (ql.bare && l?.bare.includes(ql.bare)) return 2;
    if (qa && a.includes(qa)) return 2;
    return -1;
  };
}

/** The places a filter that names a sūrah asks for, as `placeAsked` takes them: "Kahf" → ["18"], "Kahf 10" → ["18:10"].
 *  A name is a sūrah's whole name, or three letters or more of its beginning: a piece from inside a name, or "al", names none,
 *  so that a word typed for something else is not taken for a sūrah. */
export function surahPlaces(surahs: SurahRow[], query: string): string[] {
  const { surah: q, ayah } = splitQuery(query);
  if (!q || /^\d+$/.test(q)) return [];
  const score = nameScore(q);
  const begun = Math.max(foldName(q).bare.length, foldArabic(q).replace(/^ال/, "").length) >= 3;
  return surahs.filter((s) => { const k = score(s); return k === 0 || (k === 1 && begun); }).map((s) => (ayah === null ? String(s.n) : `${s.n}:${ayah}`));
}
