/**
 * Whose count of the sajdahs of recitation is marked: a setting of the reader's (Settings), the same for every rāwī. "print": the
 * signs the page packs carry, each rāwī's muṣḥaf's own (data/layout/signs.json). Else a madhhab's (data/layout/sajdahs.json):
 * the page's signs are taken out and the madhhab's put in, each after the word its books name, which is not one place for all
 * four. The sajdah of Ṣād, for the Shāfiʿīs and Ḥanbalīs a sajdah of thanks and not one of their fourteen, has its sign drawn
 * empty (`thanks`). Drawing only: no reading changes, nor what the options say.
 *
 * The line over the words that call for a sajdah goes with its sign: over those of each sajdah counted. Warsh's and Qālūn's
 * muṣḥafs draw none, so their pages have none under any count.
 */
import type { Item, PageView } from "./layout.ts";
import { rawiOf } from "./ruwat.ts";
import data from "../../data/layout/sajdahs.json" with { type: "json" };

export type Madhhab = keyof typeof data.counts;
export type SajdahCount = "print" | Madhhab;
export const SAJDAH_COUNTS: readonly SajdahCount[] = ["print", ...(Object.keys(data.counts) as Madhhab[])];
export const DEFAULT_SAJDAHS: SajdahCount = "print";

/** A madhhab's signs and lines, by the word; `thanks`: the signs of a sajdah of thanks, not of its count. */
interface Places { signs: ReadonlySet<string>; thanks: ReadonlySet<string>; lines: ReadonlySet<string> }
const lineOf: Readonly<Record<string, readonly string[]>> = data.lines;
const thanksOf = (c: object): Readonly<Record<string, string>> => (c as { thanks?: Record<string, string> }).thanks ?? {};
const places = Object.fromEntries(Object.entries(data.counts).map(([id, c]): [string, Places] => [id, {
  signs: new Set([...Object.values(c.at), ...Object.values(thanksOf(c))]), thanks: new Set(Object.values(thanksOf(c))),
  lines: new Set([...Object.keys(c.at), ...Object.keys(thanksOf(c))].flatMap((s) => lineOf[s])),
}])) as Record<Madhhab, Places>;

type Word = Extract<Item, { t: "word" }>;
/** A word of a rāwī's page with the sajdah sign and line of `count` in place of its own. */
export function wordWithSajdah(it: Word, rawi: string, count: SajdahCount): Word {
  if (count === "print") return it;
  const { sajdah: _s, thanks: _t, overline: _o, ...bare } = it, text = it.text ?? it.hafs, { signs, thanks, lines } = places[count];
  if (text == null) return bare;
  return {
    ...bare,
    ...(signs.has(it.slot) ? { sajdah: Array.from(text).length } : {}),
    ...(thanks.has(it.slot) ? { thanks: true as const } : {}),
    ...(lines.has(it.slot) && !data.no_line.includes(rawiOf(rawi)) ? { overline: true } : {}),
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
