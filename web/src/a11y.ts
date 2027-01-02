/** What a screen reader gets in place of the drawing (F22): the page's words in reading order, one element per āyah or
 *  part of an āyah, and the sentence a page turn announces. Pure functions over the page view the page is drawn from
 *  (`PageView`, after the reading's choices), so a changed option changes the text too, and the words are the view's:
 *  no text is typed here.
 *
 *  The words are each item's drawn text (`text`, else Ḥafṣ's `hafs`: the same word `layoutPage` shapes). Left out as
 *  noise to a reader of the page, kept in the picture: the stop and pause signs (U+06D6-U+06DB; they are `pause` on the
 *  item, apart from its text, and `drawnItem(…, "gap")` leaves them there) and the ḥizb sign. Kept: the sajdah sign
 *  U+06E9 (a listener should hear that there is a prostration) and the small marks inside a word's own text, which are
 *  part of its spelling. The āyah end is the page's own item: its sign and number in the rāwī's own count. */
import { asSpelt } from "./madd.ts";
import { t } from "./i18n.ts";
import { drawnItem, type PageView } from "./layout.ts";

export const esc = (s: unknown) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** The Arabic word for "sūrah" before a name: the running head's. */
export const SURAH_WORD = "سورة";

export type TextPart =
  /** A sūrah begins here (its header line). */
  | { kind: "surah"; surah: number; name: string }
  /** The basmalah the page draws under a header, or in it. */
  | { kind: "basmalah"; text: string }
  /** An āyah, or the part of one on this page: its words, and the āyah end's sign and number when it ends here. */
  | { kind: "ayah"; words: string[]; slots: string[]; end: { n: number; sign: string } | null };

/** The page's text in reading order. `surahName` fills a header that carries no name of its own. */
export function textLayer(v: Pick<PageView, "lines">, surahName: (n: number) => string | undefined = () => undefined): TextPart[] {
  const out: TextPart[] = [];
  let part: Extract<TextPart, { kind: "ayah" }> | null = null;
  const flush = () => { if (part && (part.words.length || part.end)) out.push(part); part = null; };
  for (const ln of v.lines) {
    if (ln.type === "surah_header") {
      flush();
      out.push({ kind: "surah", surah: ln.surah, name: ln.name ?? surahName(ln.surah) ?? "" });
      if (ln.text !== undefined) out.push({ kind: "basmalah", text: ln.text });
    } else if (ln.type === "basmalah") {
      flush();
      out.push({ kind: "basmalah", text: ln.text });
    } else {
      for (const it of ln.items) {
        if (it.t === "word") {
          const d = drawnItem(it, "gap");
          const text = d.text ?? d.hafs;
          if (!text) continue;
          part ??= { kind: "ayah", words: [], slots: [], end: null };
          part.words.push(asSpelt(text));
          part.slots.push(it.slot);
        } else if (it.t === "ayah") {
          part ??= { kind: "ayah", words: [], slots: [], end: null };
          part.end = { n: it.n, sign: it.text };
          flush();
        }
      }
    }
  }
  flush();
  return out;
}

/** The words of a text layer, in order (what the tests and a search compare with the view's own). */
export const layerWords = (parts: readonly TextPart[]): string[] => parts.flatMap((p) => (p.kind === "ayah" ? p.words : []));

/** The layer as HTML: a heading for a sūrah, a paragraph for the basmalah and for each āyah or part of one (the
 *  āyah end's sign and number last). The element is `lang="ar" dir="rtl"` and visually hidden by its caller.
 *
 *  `words`: each word of an āyah is an element of its own, which the keys and a screen reader go to and press (the card of
 *  the word); one that a choice can change (`choices`: slots) is described by the element `hint`. No role on them: a page
 *  read through is its words and nothing between them. */
export function textLayerHtml(parts: readonly TextPart[], words?: { choices: ReadonlySet<string>; hint: string }): string {
  const word = (text: string, slot: string) => (words
    ? `<span data-word="${esc(slot)}" tabindex="-1"${words.choices.has(slot) ? ` aria-describedby="${words.hint}"` : ""}>${esc(text)}</span>`
    : esc(text));
  return parts.map((p) => {
    if (p.kind === "surah") return `<h3>${p.name ? `${SURAH_WORD} ${esc(p.name)}` : SURAH_WORD}</h3>`;
    if (p.kind === "basmalah") return `<p>${esc(p.text)}</p>`;
    return `<p>${[...p.words.map((w, i) => word(w, p.slots[i])), ...(p.end ? [esc(p.end.sign)] : [])].join(" ")}</p>`;
  }).join("");
}

/** Where a key moves the word in hand, among a page's words in reading order (`line`: the word's; `mid`: its middle
 *  across the page): another of them; past the page's first or last (`back`, `on`); null: not a key of the words. A
 *  muṣḥaf is read right to left, whatever the interface's language: ← is the next word. ↑ and ↓ go to the nearest word of
 *  the line above or below, Home and End to the line's first and last. */
export function wordMove(words: readonly { line: number; mid: number }[], i: number, key: string): number | "back" | "on" | null {
  if (key === "ArrowLeft") return i + 1 < words.length ? i + 1 : "on";
  if (key === "ArrowRight") return i > 0 ? i - 1 : "back";
  const at = words[i];
  if (!at || !["ArrowUp", "ArrowDown", "Home", "End"].includes(key)) return null;
  if (key === "Home") return words.findIndex((w) => w.line === at.line);
  if (key === "End") return words.findLastIndex((w) => w.line === at.line);
  const lines = words.map((w) => w.line).filter((n) => (key === "ArrowDown" ? n > at.line : n < at.line));
  if (!lines.length) return i;
  const line = key === "ArrowDown" ? Math.min(...lines) : Math.max(...lines);
  let best = i, off = Infinity;
  words.forEach((w, j) => { if (w.line === line && Math.abs(w.mid - at.mid) < off) { off = Math.abs(w.mid - at.mid); best = j; } });
  return best;
}

/** "A, B and C". */
const list = (xs: readonly string[]) => (xs.length > 1 ? t("{0} and {1}", xs.slice(0, -1).join(t(", ")), xs[xs.length - 1]) : xs[0] ?? "");

/** What the live region says after a page turn or a change of rāwī: who is read (two when comparing), the page, and the
 *  sūrah(s) on it. */
export function announcement(rawi: readonly string[], page: number, surahs: readonly string[]): string {
  const who = rawi.length > 1 ? t("Comparing {0} with {1}", rawi[0], rawi.slice(1).join(t(", "))) : rawi[0] ?? "";
  return [who, t("page {0}", page), list(surahs)].filter(Boolean).join(t(", "));
}
