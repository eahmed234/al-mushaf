/**
 * Searching the text: the words typed, as a phone's keyboard writes them, against the muṣḥaf's words in plain spelling
 * (KFGQPC's Ḥafṣ data has each āyah so: `aya_text_emlaey`). scripts/assets.mjs publishes them once, `search.json`; the reader
 * fetches it when something is first searched for. Every āyah is Ḥafṣ's, by his number; the place it opens is the same words'
 * in the rāwī read. No DOM.
 */
import { latinDigits } from "./nav.ts";

export const SEARCH_SCHEMA = 1;
export const SEARCH_FILE = "search.json";
/** `surahs[s - 1][a - 1]`: the āyah's words in plain spelling, no vowels. */
export interface SearchText { schema: number; surahs: string[][] }

/** KFGQPC's rows as the file has them. Throws where an āyah is missing or has something besides letters and spaces. */
export function searchText(rows: readonly { sora: number; aya_no: number; aya_text_emlaey: string }[]): SearchText {
  const surahs: string[][] = [];
  for (const r of rows) {
    const text = r.aya_text_emlaey.replace(/\s+/g, " ").trim(), row = (surahs[r.sora - 1] ??= []);
    if (!/^[ء-غف-ي ]+$/.test(text)) throw new Error(`search: ${r.sora}:${r.aya_no} is not plain letters`);
    if (row.length !== r.aya_no - 1) throw new Error(`search: ${r.sora}:${r.aya_no} after ${r.sora}:${row.length}`);
    row.push(text);
  }
  if (surahs.length !== 114) throw new Error(`search: ${surahs.length} sūrahs`);
  return { schema: SEARCH_SCHEMA, surahs };
}

const SAME: Readonly<Record<string, string>> = { أ: "ا", إ: "ا", آ: "ا", ٱ: "ا", ى: "ي", ة: "ه", ؤ: "و", ئ: "ي", ی: "ي", ک: "ك" };
/** Letters that are written for one another made one; letter for letter, so that a place in it is the same place in the text. */
export const foldLetters = (s: string): string => s.replace(/[\u0623\u0625\u0622\u0671\u0649\u0629\u0624\u0626\u06cc\u06a9]/g, (c) => SAME[c]);
/** What was typed: no vowels, no tatweel, single spaces, folded. */
export const foldQuery = (q: string): string => foldLetters(q.replace(/[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]/g, "")).replace(/\s+/g, " ").trimStart();
/** The same with no alif: مالك and ملك, which one reader writes with it and another without. */
const folded = new WeakMap<SearchText, string[][]>();
const foldedOf = (t: SearchText) => { let f = folded.get(t); if (!f) folded.set(t, (f = t.surahs.map((ayat) => ayat.map((x) => ` ${foldLetters(x)} `)))); return f; };
const bare = (s: string) => s.replace(/ا/g, "");

/** Whether something typed is to be looked for in the text: Arabic, of two letters at least, and no number. */
export const searchable = (q: string): boolean => /[ء-ي]/.test(q) && foldQuery(q).replace(/ /g, "").length >= 2 && !/\d/.test(latinDigits(q));

export interface Hit {
  surah: number;
  ayah: number;
  text: string;
  /** Where in the text it was found: [start, end); null where only a spelling near it was. */
  at: [number, number] | null;
}
/** The āyāt that hold what was typed, in the muṣḥaf's order, those where a word begins with it before those where it is inside one;
 *  where there are none, those that hold it but for an alif. At most `max` are given; `total` counts them all. */
export function search(t: SearchText, query: string, max = 60): { hits: Hit[]; total: number; near: boolean } {
  const q = foldQuery(query);
  if (!q.trim()) return { hits: [], total: 0, near: false };
  const starts: Hit[] = [], inside: Hit[] = [], near: Hit[] = [];
  const plain = foldedOf(t);
  t.surahs.forEach((ayat, s) => ayat.forEach((text, a) => {
    const f = plain[s][a], w = f.indexOf(` ${q}`), i = w >= 0 ? w : f.indexOf(q) - 1;
    const hit = (at: Hit["at"]): Hit => ({ surah: s + 1, ayah: a + 1, text, at });
    if (i >= 0 || w >= 0) (w >= 0 ? starts : inside).push(hit([i, Math.min(text.length, i + q.trimEnd().length)]));
    else if (!starts.length && !inside.length && bare(q).trim().length >= 2 && bare(f).includes(` ${bare(q)}`)) near.push(hit(null));
  }));
  const found = [...starts, ...inside], all = found.length ? found : near;
  return { hits: all.slice(0, max), total: all.length, near: !found.length && near.length > 0 };
}

/** The part of a long āyah round what was found, cut between words: [before, found, after]. */
export function snippet(h: Hit, room = 60): [string, string, string] {
  const [a, b] = h.at ?? [0, 0];
  let from = Math.max(0, a - Math.floor(room / 3)), to = Math.min(h.text.length, Math.max(b, from + room));
  if (from > 0) from = Math.min(a, h.text.indexOf(" ", from) + 1 || a);
  if (to < h.text.length) { const cut = h.text.lastIndexOf(" ", to); if (cut > b) to = cut; }
  return [(from > 0 ? "… " : "") + h.text.slice(from, a), h.text.slice(a, b), h.text.slice(b, to) + (to < h.text.length ? " …" : "")];
}
