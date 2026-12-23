/** Where the word of a card is, in the rāwī's own numbering. A slot is a spine id in Ḥafṣ's numbering, so neither its
 *  āyah nor its place in the āyah can be shown as it stands. */
import { verseOf, type PageView } from "./layout.ts";

export interface WordPlace {
  surah: number;
  /** The rāwī's āyah; null where the page has no āyah end of the sūrah to tell it by. */
  ayah: number | null;
  /** The word's place in that āyah, from 1; null where the page does not show where the āyah begins. */
  word: number | null;
  /** Ḥafṣ's āyah (the slot's). */
  hafs: string;
}

/** `startsHere`: the āyah begins on this page (the āyah index says), for one with no āyah end before it here; null
 *  where that is not known. */
export function wordPlace(v: Pick<PageView, "lines" | "ayah_count">, slot: string, startsHere: boolean | null = null): WordPlace {
  const [surah, a, k] = slot.split(":");
  const hafs = a.replace(/[a-h]$/, "");
  const ayah = verseOf(v, slot) ?? (v.ayah_count === "kufi" ? Number(hafs) : null);
  let count = 0, bounded = false, found = false;
  for (const ln of v.lines) {
    if (found) break;
    if (ln.type === "surah_header") { if (ln.surah === Number(surah)) { count = 0; bounded = true; } continue; }
    if (ln.type !== "text") continue;
    for (const it of ln.items) {
      if (it.slot.split(":")[0] !== surah) continue;
      if (it.t === "ayah") { count = 0; bounded = true; }
      else if (it.t === "word") {
        count++;
        if (it.slot === slot) { found = true; break; }
      }
    }
  }
  // Ḥafṣ's count: the slot's own numbers are the rāwī's
  const word = !found ? null : bounded || startsHere ? count : v.ayah_count === "kufi" ? Number.parseInt(k, 10) : null;
  return { surah: Number(surah), ayah, word, hafs: `${surah}:${hafs}` };
}

/** One line: "Āyah 2:14 · word 9"; where the rāwī's āyah is not Ḥafṣ's, the count's name and Ḥafṣ's beside it. */
export function placeLine(p: WordPlace, countName: string | undefined): string {
  if (p.ayah === null) return `Ḥafṣ ${p.hafs}`;
  const own = `${p.surah}:${p.ayah}`;
  return [`Āyah ${own}`, p.word === null ? "" : `word ${p.word}`, ...(own === p.hafs ? [] : [countName ?? "", `Ḥafṣ ${p.hafs}`])]
    .filter(Boolean).join(" · ");
}
