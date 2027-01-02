/** What the word card says of a word: its rules, and where it is in the rāwī's own numbering. A slot is a spine id in
 *  Ḥafṣ's numbering, so neither its āyah nor its place in the āyah can be shown as it stands. */
import { t } from "./i18n.ts";
import { verseOf, type Item, type PageView, type ViewRule } from "./layout.ts";

/** A rule on the card, and the neighbour it is read with where it is kept on that word. */
export type CardRule = ViewRule & { with: "next" | "before" | null };

/** The rules of a word's card, those that differ from Ḥafṣ first: the word's own, and each rule a mark on its letters
 *  stands for. A rule that joins two words is kept on one and marks both (a naql is the second word's, and the vowel it
 *  moves is marked on the first), and the card of either names it. */
export function cardRules(v: Pick<PageView, "rules">, word: Extract<Item, { t: "word" }>): CardRule[] {
  const marked = new Set((word.marks ?? []).map((m) => m.rule));
  return v.rules.filter((x) => x.slot === word.slot || marked.has(x.id))
    .map((x): CardRule => ({ ...x, with: x.slot === word.slot ? null : after(x.slot, word.slot) ? "next" : "before" }))
    .sort((a, b) => Number(b.differs) - Number(a.differs));
}
/** Whether slot `a` comes after slot `b` (sūrah, āyah and its letter, word). */
function after(a: string, b: string): boolean {
  const key = (s: string) => { const [su, ay, w] = s.split(":"); return [Number(su), parseInt(ay, 10), ay.replace(/^\d+/, "").codePointAt(0) ?? 0, parseInt(w, 10)]; };
  const x = key(a), y = key(b), i = x.findIndex((n, j) => n !== y[j]);
  return i >= 0 && x[i] > y[i];
}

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

/** One line: "Āyah 2:14 · word 9"; where the rāwī's āyah is not Ḥafṣ's, the count's name and Ḥafṣ's number beside it,
 *  each said to be a count. */
export function placeLine(p: WordPlace, countName: string | undefined): string {
  if (p.ayah === null) return `Ḥafṣ ${p.hafs}`;
  const own = `${p.surah}:${p.ayah}`;
  return [`Āyah ${own}`, p.word === null ? "" : `word ${p.word}`, ...(own === p.hafs ? [] : [countName ? `${countName} count` : "", `Ḥafṣ’s count ${p.hafs}`])]
    .filter(Boolean).join(" · ");
}

/** The line as the card draws it: it breaks between its parts and never inside one (the dot stays with the part before). */
export const placeHtml = (line: string, esc: (s: string) => string): string =>
  line.split(" · ").map((part) => `<span style="white-space:nowrap">${esc(part)}</span>`).join("\u00a0· ");

/** What the card says of a word as the readers' farsh: `wujuh`, the ways its choice has, null with none; `farsh`, the word
 *  is marked as one; `verse`, a verse on it is still to be given. It names no rāwī and says of none whom he is with: the
 *  page does not tell that. */
export function farshSentence(wujuh: number | null, farsh: boolean, verse: boolean): string | null {
  if (wujuh !== null) return t("Farsh: {0} ways to read the word itself:", wujuh);
  return farsh || verse ? t("Farsh: the readers differ on the word itself here.") : null;
}
