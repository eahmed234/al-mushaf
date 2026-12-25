/** The āyāt on a page, in the rāwī's own numbering, with the words each has there: what a jump to an āyah marks, what a
 *  bookmark names and what is shared. Pure functions over the page view; no count is known here (the numbers are the view's
 *  `ayah` items). */
import { textLayer } from "./a11y.ts";
import type { PageView } from "./layout.ts";

export interface PageAyah {
  surah: number;
  /** Null where the page has no āyah end of the sūrah to tell it by (an āyah longer than a page). */
  ayah: number | null;
  /** Its words on this page. */
  slots: string[];
  words: string[];
  /** Whether its end is on this page, and its sign there. */
  end: string | null;
  /** Whether its first word is on this page, as far as the page can tell: an āyah that opens the page may have begun before it. */
  begins: boolean;
}

export function ayatOf(v: Pick<PageView, "lines">): PageAyah[] {
  const out: PageAyah[] = [];
  let before: { surah: number; ayah: number } | null = null;
  for (const p of textLayer(v)) {
    if (p.kind === "surah") before = { surah: p.surah, ayah: 0 };
    if (p.kind !== "ayah") continue;
    const surah = p.slots.length ? +p.slots[0].split(":")[0] : before?.surah ?? 0;
    const follows = before?.surah === surah;
    const ayah = p.end?.n ?? (follows ? before!.ayah + 1 : null);
    out.push({ surah, ayah, slots: p.slots, words: p.words, end: p.end?.sign ?? null, begins: follows });
    if (ayah !== null) before = { surah, ayah };
  }
  return out;
}
/** The āyah a word is in, or null where the word is not on the page. */
export const ayahAt = (v: Pick<PageView, "lines">, slot: string): PageAyah | null => ayatOf(v).find((a) => a.slots.includes(slot)) ?? null;

/** An āyah's words on a page it is known to be on (the āyah index says which): where no end on the page tells its number, the
 *  part of the sūrah that has none. */
export function wordsOfAyah(v: Pick<PageView, "lines">, surah: number, ayah: number): string[] {
  const of = ayatOf(v).filter((a) => a.surah === surah);
  return (of.find((a) => a.ayah === ayah) ?? of.find((a) => a.ayah === null))?.slots ?? [];
}

/** The boxes that hold some words, one for each run of them side by side on a line. */
export function runsOf(words: readonly { slot: string; line: number; x0: number; x1: number; y0: number; y1: number }[], slots: ReadonlySet<string>): { x0: number; x1: number; y0: number; y1: number }[] {
  const out: { x0: number; x1: number; y0: number; y1: number }[] = [];
  let line = -1, open = false;
  for (const w of words) {
    if (!slots.has(w.slot)) { open = false; continue; }
    if (open && w.line === line) {
      const q = out[out.length - 1];
      q.x0 = Math.min(q.x0, w.x0); q.x1 = Math.max(q.x1, w.x1); q.y0 = Math.min(q.y0, w.y0); q.y1 = Math.max(q.y1, w.y1);
    } else out.push({ x0: w.x0, x1: w.x1, y0: w.y0, y1: w.y1 });
    open = true; line = w.line;
  }
  return out;
}
