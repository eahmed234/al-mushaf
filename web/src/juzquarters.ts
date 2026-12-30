/**
 * The quarters of the juzʾ, as a 13-line Indo-Pak print marks them (data/layout/juz_quarters_indopak13.json): it has no ḥizb. Each
 * juzʾ has four parts, named by the print's own four words; a quarter's word stands in the margin beside the line that holds the
 * āyah end before it. Built once by scripts/assets.mjs into each layout's site.json (`JuzQuarters`), and the same for every rāwī.
 * The reader shows them where its divisions are the Indo-Pak ones (src/edition.ts `divisions`). No DOM.
 */
import { compareSlots } from "./edition.ts";
import type { PageView } from "./layout.ts";

/** A juzʾ's four parts, by the ids of the data's `words`: the juzʾ's beginning, then its quarter, half and three quarters. */
export const PARTS = ["juz", "rub", "nisf", "thalatha"] as const;

export interface JuzQuarters {
  /** The print's four words, in the order of `PARTS`. */
  words: string[];
  /** Per part, the first of the muṣḥaf first (120): the word it begins with, the word before it, and the page of the layout it
   *  begins on. */
  slots: string[];
  before: string[];
  pages: number[];
  /** The juzʾ each page of the layout begins in by this print, page 1 first; null before its first juzʾ (al-Fātiḥah). */
  juz: (number | null)[];
}

/** By "s:a" of the āyah that begins there, the word before it: the slot of the āyah end before. `pages`: Ḥafṣ's, as the āyah
 *  index reads them (src/nav.ts), so that an āyah is numbered as the data numbers it. */
export function wordsBefore(pages: Iterable<[page: number, view: Pick<PageView, "lines">]>): Map<string, string> {
  const ends: string[] = [], out = new Map<string, string>();
  for (const [, v] of pages) for (const l of v.lines) if (l.type === "text") for (const it of l.items) if (it.t === "ayah") ends.push(it.slot);
  ends.forEach((slot, i) => {
    const [s, a] = slot.split(":").map(Number);
    if (i) out.set(`${s}:${a}`, ends[i - 1]);
  });
  return out;
}

/** What site.json says of a layout's quarters, from the data file (`data`), the words before each āyah (`wordsBefore`), the page of
 *  each āyah and each page's first word (`ref` begins with it). Throws where the file is not 30 juzʾ of four parts in order. */
export function buildJuzQuarters(data: unknown, before: ReadonlyMap<string, string>, pageOf: (surah: number, ayah: number) => number | null,
  firsts: readonly { page: number; ref: string }[]): JuzQuarters {
  const { words, marks } = data as { words?: Record<string, unknown>; marks?: { juz: number; mark: string; at: string }[] };
  const said = PARTS.map((p) => words?.[p]);
  if (!said.every((w): w is string => typeof w === "string" && w !== "")) throw new Error(`the quarters of the juzʾ: no word for ${PARTS.filter((_, i) => !said[i]).join(", ")}`);
  if (marks?.length !== 120) throw new Error(`${marks?.length ?? 0} marks of the juzʾ, not 30 juzʾ of four parts`);
  const out: JuzQuarters = { words: said, slots: [], before: [], pages: [], juz: [] };
  marks.forEach((m, i) => {
    const juz = Math.floor(i / 4) + 1, part = PARTS[i % 4];
    if (m.juz !== juz || m.mark !== part) throw new Error(`mark ${i + 1} of the juzʾ is juzʾ ${m.juz}'s ${m.mark}, not juzʾ ${juz}'s ${part}`);
    const [s, a] = /^\d+:\d+$/.test(m.at) ? m.at.split(":").map(Number) : [0, 0], slot = `${s}:${a}:1`;
    const prior = before.get(m.at), page = pageOf(s, a);
    if (!prior || page === null) throw new Error(`juzʾ ${juz} ${part}: no āyah ${m.at} to begin at`);
    if (i && compareSlots(slot, out.slots[i - 1]) <= 0) throw new Error(`juzʾ ${juz} ${part} at ${m.at} is not after ${out.slots[i - 1]}`);
    out.slots.push(slot);
    out.before.push(prior);
    out.pages.push(page);
  });
  const starts = out.slots.filter((_, i) => i % 4 === 0);
  let was = 0;
  for (const { page, ref } of firsts) {
    const first = ref.split("-")[0], j = starts.filter((s) => compareSlots(s, first) <= 0).length;
    if (j < was || j > was + 1) throw new Error(`page ${page} is in juzʾ ${j}, after ${was}`);
    was = j;
    while (out.juz.length < page - 1) out.juz.push(null);
    out.juz[page - 1] = j || null;
  }
  if (was !== 30) throw new Error(`the last page is in juzʾ ${was}, not 30`);
  return out;
}

/** The first page of each juzʾ. */
export const juzStartPages = (q: Pick<JuzQuarters, "pages">): number[] => q.pages.filter((_, i) => i % 4 === 0);

/** A part: its place from 0, its juzʾ, which part of the juzʾ it is (0: the juzʾ begins), and whether it begins on the page. */
export interface PartOn { i: number; juz: number; part: number; begins: boolean }

/** The first part that begins on a page, else the one the page is in; null before the first. */
export function partOn(q: Pick<JuzQuarters, "pages">, page: number): PartOn | null {
  const at = q.pages.indexOf(page), i = at >= 0 ? at : q.pages.findLastIndex((p) => p < page);
  return i < 0 ? null : { i, juz: Math.floor(i / 4) + 1, part: i % 4, begins: at >= 0 };
}

/** The juzʾ's side of the running head: the juzʾ the page begins in (`juz`), and the part of it by the print's word: the one that
 *  begins on the page, else the one it is in; a juzʾ that begins further down is named too. */
export function partHead(q: Pick<JuzQuarters, "words" | "pages">, page: number, juz: number | null, digits: (n: number) => string): string {
  const on = partOn(q, page), name = (j: number) => `${q.words[0]} ${digits(j)}`;
  const tail = !on ? "" : on.part ? q.words[on.part] : on.begins && on.juz !== juz ? name(on.juz) : "";
  return [juz ? name(juz) : "", tail].filter(Boolean).join(" · ");
}

/** Go to's list of one juzʾ: its four parts, the one the page `here` is in marked. */
export function partList(q: JuzQuarters, juz: number, here: number): { word: string; slot: string; page: number; current: boolean }[] {
  const on = partOn(q, here)?.i;
  return PARTS.map((_, k) => {
    const i = (juz - 1) * 4 + k;
    return { word: q.words[k], slot: q.slots[i], page: q.pages[i], current: on === i };
  });
}

/** What the margin writes: by the word before each quarter, the quarter's word (the print writes a juzʾ's own beside its page's top,
 *  with its number: none is drawn here). */
export const marginWords = (q: Pick<JuzQuarters, "words" | "before">): ReadonlyMap<string, string> =>
  new Map(q.before.flatMap((slot, i) => (i % 4 ? [[slot, q.words[i % 4]] as const] : [])));

/** A page without the ḥizb signs: these prints have none. */
export const withoutHizb = <V extends PageView>(v: V): V => ({
  ...v, lines: v.lines.map((l) => (l.type === "text" ? { ...l, items: l.items.filter((it) => it.t !== "hizb") } : l)),
});
