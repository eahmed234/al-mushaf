/**
 * Whose count of the sajdahs of recitation is marked: a setting of the reader's (View), the same for every rāwī. "print": the
 * signs the page packs carry, each rāwī's muṣḥaf's own (data/layout/signs.json). Else a madhhab's (data/layout/sajdahs.json):
 * the page's signs are taken out and the madhhab's put in, each after the word its books name, which is not one place for all
 * four. Drawing only: no reading changes, nor what the options say.
 *
 * The line over the words that call for a sajdah goes with its sign: over those of each sajdah counted. Warsh's and Qālūn's
 * muṣḥafs draw none, so their pages have none under any count.
 */
import type { Item, PageView } from "./layout.ts";
import data from "../../data/layout/sajdahs.json" with { type: "json" };

export type Madhhab = keyof typeof data.counts;
export type SajdahCount = "print" | Madhhab;
export const SAJDAH_COUNTS: readonly SajdahCount[] = ["print", ...(Object.keys(data.counts) as Madhhab[])];
export const DEFAULT_SAJDAHS: SajdahCount = "print";

/** A madhhab's signs and lines, by the word. */
interface Places { signs: ReadonlySet<string>; lines: ReadonlySet<string> }
const lineOf: Readonly<Record<string, readonly string[]>> = data.lines;
const places = Object.fromEntries(Object.entries(data.counts).map(([id, c]): [string, Places] => [id, {
  signs: new Set(Object.values(c.at)), lines: new Set(Object.keys(c.at).flatMap((s) => lineOf[s])),
}])) as Record<Madhhab, Places>;

type Word = Extract<Item, { t: "word" }>;
/** A word of a rāwī's page with the sajdah sign and line of `count` in place of its own. */
export function wordWithSajdah(it: Word, rawi: string, count: SajdahCount): Word {
  if (count === "print") return it;
  const { sajdah: _s, overline: _o, ...bare } = it, text = it.text ?? it.hafs, { signs, lines } = places[count];
  if (text == null) return bare;
  return {
    ...bare,
    ...(signs.has(it.slot) ? { sajdah: Array.from(text).length } : {}),
    ...(lines.has(it.slot) && !data.no_line.includes(rawi) ? { overline: true } : {}),
  };
}

/** The view with the sajdahs of `count` in place of its own. */
export function withSajdahs<V extends PageView>(view: V, count: SajdahCount): V {
  if (count === "print") return view;
  return {
    ...view,
    lines: view.lines.map((l) => (l.type !== "text" ? l : { ...l, items: l.items.map((it) => (it.t === "word" ? wordWithSajdah(it, view.rawi, count) : it)) })),
  };
}
