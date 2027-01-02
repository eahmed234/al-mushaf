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
import { drawnItem, type DrawList, type Item, type PageView } from "./layout.ts";
import { cardRules } from "./card.ts";
import type { RuleLabeller } from "./labels.ts";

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
 *  āyah end's sign and number last). The element is `lang="ar" dir="rtl"` and laid over the drawing, unseen, by its caller.
 *
 *  `words`: each word of an āyah is an element of its own, which the keys and a screen reader go to and press (the card of
 *  the word), and it holds the space after it, so that the paragraph has no text of its own (a reader by paragraph says
 *  its words, not the spaces between them); so does the āyah end. A word is described by what is said after it: `noted`
 *  (slot: the element that says how it is read otherwise than by Ḥafṣ), and `hint` for one a choice can change
 *  (`choices`: slots). No role on them: a page read through is its words and nothing between them. */
export function textLayerHtml(parts: readonly TextPart[], words?: { choices: ReadonlySet<string>; hint: string; noted?: ReadonlyMap<string, string> }): string {
  const ayah = (p: Extract<TextPart, { kind: "ayah" }>) => {
    const end = p.end ? [esc(p.end.sign)] : [];
    if (!words) return [...p.words.map(esc), ...end].join(" ");
    const gap = (i: number) => (i + 1 < p.words.length || p.end ? " " : "");
    return p.words.map((w, i) => {
      const slot = p.slots[i], by = [words.noted?.get(slot), words.choices.has(slot) ? words.hint : undefined].filter(Boolean).join(" ");
      return `<span data-word="${esc(slot)}" tabindex="-1"${by ? ` aria-describedby="${by}"` : ""}>${esc(w)}${gap(i)}</span>`;
    }).join("") + (p.end ? `<span data-end>${end[0]}</span>` : "");
  };
  return parts.map((p) => {
    if (p.kind === "surah") return `<h3>${p.name ? `${SURAH_WORD} ${esc(p.name)}` : SURAH_WORD}</h3>`;
    if (p.kind === "basmalah") return `<p>${esc(p.text)}</p>`;
    return `<p>${ayah(p)}</p>`;
  }).join("");
}

/** The words read otherwise than by Ḥafṣ, each with the short names of the rules that make it so (the card's and the
 *  labels' own; none where only the spelling differs, or a rule has no name). By the same two facts the card tells it by:
 *  the word is written differently, or a rule of it `differs`. */
export function unlikeHafs(v: Pick<PageView, "lines" | "rules">, labelled: RuleLabeller): Map<string, string[]> {
  const out = new Map<string, string[]>();
  for (const ln of v.lines) {
    if (ln.type !== "text") continue;
    for (const it of ln.items) {
      if (it.t !== "word") continue;
      const word = it as Extract<Item, { t: "word" }>;
      const rules = cardRules(v, word).filter((x) => x.differs);
      if (!rules.length && !(word.hafs && word.text != null && word.text !== word.hafs)) continue;
      out.set(word.slot, [...new Set(rules.flatMap((x) => labelled(x)?.bar ?? []))]);
    }
  }
  return out;
}

/** A place over the drawing, in hundredths of its width and height (the page is drawn at any size). */
/** The clicks on the page that are a screen reader's: those with no press of a pointer before them. A press begun on the
 *  page is the page's however it ends (a tap, a long press, a turn, a drag, a cancel), and the click that follows it is its
 *  own, answered or not; `open` is asked for the others alone. Returns `spent`, for a press whose click never reaches the page. */
export function aloneClicks(page: Pick<EventTarget, "addEventListener">, open: (e: Event) => void): () => void {
  /** When the last press on the page ended; its click comes at once after. */
  let ended = -Infinity;
  const spent = () => { ended = -Infinity; };
  page.addEventListener("pointerdown", spent, true);
  for (const type of ["pointerup", "pointercancel"]) page.addEventListener(type, (e) => { ended = e.timeStamp; }, true);
  page.addEventListener("click", (e) => { const alone = e.timeStamp - ended > SAME_PRESS; spent(); if (alone) open(e); });
  return spent;
}
const SAME_PRESS = 800;

export interface Box { left: number; top: number; width: number; height: number }

/** Where the layer's elements lie, so that a word is found by touch where it is drawn, and a screen reader's press on it
 *  falls on it: each word's own box, the āyah end's beside the last word before it, and a header's and a basmalah's over
 *  their lines, in the layer's order. */
export function layerBoxes(view: Pick<PageView, "lines">, dl: Pick<DrawList, "x0" | "width" | "height" | "words" | "lines">) {
  // (the drawing's own viewBox: src/paint.ts)
  const W = Math.ceil(dl.width), H = Math.ceil(dl.height);
  const box = (x0: number, x1: number, y0: number, y1: number): Box =>
    ({ left: (x0 - dl.x0) / W * 100, top: y0 / H * 100, width: (x1 - x0) / W * 100, height: (y1 - y0) / H * 100 });
  const drawn = new Map(dl.words.map((w) => [w.slot, w]));
  // a line's box about its baseline, the same for every line: taken from the first word
  const w0 = dl.words[0], at0 = w0 && dl.lines.find((l) => l.n === w0.line);
  const tall = w0 ? w0.y1 - w0.y0 : H / Math.max(1, dl.lines.length), under = w0 && at0 ? w0.y1 - at0.y : 0;
  const left = Math.min(...dl.words.map((w) => w.x0), W + dl.x0), right = Math.max(...dl.words.map((w) => w.x1), dl.x0);
  const line = (n: number): [number, number, number, number] => {
    const l = dl.lines.find((x) => x.n === n), bottom = l ? l.y + under : tall;
    return [left < right ? left : dl.x0, left < right ? right : dl.x0 + W, bottom - tall, bottom];
  };
  const headings: Box[] = [], basmalahs: Box[] = [];
  for (const ln of view.lines) {
    if (ln.type === "surah_header") {
      const [x0, x1, y0, y1] = line(ln.n), half = (y0 + y1) / 2, both = ln.text !== undefined;
      headings.push(box(x0, x1, y0, both ? half : y1));
      if (both) basmalahs.push(box(x0, x1, half, y1));
    } else if (ln.type === "basmalah") basmalahs.push(box(...line(ln.n)));
  }
  return {
    headings, basmalahs,
    word: (slot: string): Box | undefined => { const w = drawn.get(slot); return w && box(w.x0, w.x1, w.y0, w.y1); },
    /** The āyah end: left of the part's last word (`slot`), as the line is read. */
    end: (slot: string): Box | undefined => { const w = drawn.get(slot); return w && box(Math.max(dl.x0, w.x0 - (w.y1 - w.y0) / 2), w.x0, w.y0, w.y1); },
  };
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
