/**
 * The pause signs of the 13-line Indo-Pak muṣḥaf in place of the app's own (the Madinah print's, which the page packs carry):
 * a setting of the reader's, for any layout and either script. An edition mark set like the rukūʿ marks: one table by
 * spine word id (data/layout/pause_indopak13.json, src/pause_table.ts), the same for every rāwī but for the word saktah, which
 * is Ḥafṣ's alone (`hafs_only`).
 *
 * Where a word's signs stand is the rāwī's own page: over the circle where his count ends an āyah after the word, else after
 * the word. So at an āyah end that only another count has, the print's sign for that (`five`) is left out where the
 * circle is drawn, and where he has no circle at one of the print's own, its signs stand after the word.
 *
 * On the 16-line pages the app's own set is that print's: where Darussalam's muṣḥaf has another sign than the text, the page
 * has the print's (data/layout/pause_darussalam16.json, src/pause_print16.ts; decisions.md, "The 16-line pages"). Free
 * text is no print's page, and keeps the text's own.
 */
import type { PageView, Pause } from "./layout.ts";
import { PAUSE_SIGN_NAMES, type PauseSignName } from "./pause_shapes.ts";
import { rawiOf } from "./ruwat.ts";

export interface PauseTable {
  /** Word → the names of the signs after it, the lowest first. */
  words: Readonly<Record<string, string>>;
  /** Word → the names of the signs over the circle of the āyah it ends. */
  ends: Readonly<Record<string, string>>;
  /** The names of the signs that only Ḥafṣ's pages have. */
  hafs_only: readonly string[];
}

/** Where Darussalam's 16-line muṣḥaf has another sign than the text: the app's own signs by name. */
export interface PrintSigns {
  /** Word → the sign the print has after it; "": it has none there. */
  words: Readonly<Record<string, string>>;
  /** Word → the sign over the circle of the āyah it ends. */
  ends: Readonly<Record<string, string>>;
  /** A sign's name → its code point, as "U+06D8". */
  signs: Readonly<Record<string, string>>;
}

/** The spine word a slot belongs to (an added word has a letter after its number). */
const base = (slot: string) => slot.replace(/[a-h]$/, "");

/** The signs at a word on a page of `rawi`, over a circle or not; undefined for none. */
function signsAt(t: PauseTable, rawi: string, slot: string, circle: boolean): string | undefined {
  const names = (t.words[slot] ?? t.ends[slot])?.split(" ").filter((n) => !(circle && n === "five") && (rawiOf(rawi) === "hafs" || !t.hafs_only.includes(n)));
  return names?.length ? names.map((n) => String.fromCodePoint(PAUSE_SIGN_NAMES[n as PauseSignName])).join("") : undefined;
}

/** The last item of each spine word on the page, and the spine words an āyah's circle follows. */
function places(view: Pick<PageView, "lines">): { last: Map<string, unknown>; circled: Set<string> } {
  const last = new Map<string, unknown>(), circled = new Set<string>();
  let word: string | null = null;
  for (const l of view.lines) if (l.type === "text") for (const it of l.items) {
    if (it.t === "word" && (it.text ?? it.hafs) != null) last.set((word = base(it.slot)), it);
    else if (it.t === "ayah" && word !== null) circled.add(word);
  }
  return { last, circled };
}

/** The view with the table's signs in place of its own. */
export function withPauseSigns<V extends PageView>(view: V, t: PauseTable): V {
  const { last, circled } = places(view);
  let word: string | null = null;
  return {
    ...view,
    lines: view.lines.map((l) => l.type !== "text" ? l : {
      ...l,
      items: l.items.map((it) => {
        if (it.t === "ayah") {
          const mark = word === null ? undefined : signsAt(t, view.rawi, word, true);
          return mark ? { ...it, pause: { mark, at: 0, set: "indopak" as const } } : it;
        }
        if (it.t !== "word") return it;
        const { pause: _own, ...bare } = it, text = it.text ?? it.hafs;
        if (text == null) return bare;
        word = base(it.slot);
        const mark = last.get(word) === it && !circled.has(word) ? signsAt(t, view.rawi, word, false) : undefined;
        return mark ? { ...bare, pause: { mark, at: Array.from(text).length, set: "indopak" as const } } : bare;
      }),
    }),
  };
}

/** The spine word before the page's first word, where that is of the same āyah. */
function wordBefore(view: Pick<PageView, "lines">): string | null {
  for (const l of view.lines) if (l.type === "text") for (const it of l.items) {
    if (it.t === "hizb" || it.t === "ayah") continue;
    const [s, a, w] = base(it.slot).split(":").map(Number);
    return `${s}:${a}:${w - 1}`;
  }
  return null;
}

/** The table's signs after the word before the page's first, where that word is of the same āyah (`Beside.beforeSigns`). */
export function signsBefore(view: Pick<PageView, "rawi" | "lines">, t: PauseTable): Pick<Pause, "mark"> | null {
  const word = wordBefore(view), mark = word === null ? undefined : signsAt(t, view.rawi, word, false);
  return mark ? { mark } : null;
}

/** The print's sign of that name; "" for none. */
const signOf = (t: PrintSigns, name: string): string => (name ? String.fromCodePoint(parseInt(t.signs[name].slice(2), 16)) : "");

/** The view with the 16-line print's signs where they are other than its own. A sign of `words` is put after its word,
 *  as the text's own are, and is not drawn where the rāwī's āyah ends there (src/layout/lines.ts `withoutEndSigns`); one of
 *  `ends` stands over the circle, or after the word where his count has none. */
export function withPrintSigns<V extends PageView>(view: V, t: PrintSigns): V {
  const { last, circled } = places(view);
  let word: string | null = null;
  return {
    ...view,
    lines: view.lines.map((l) => l.type !== "text" ? l : {
      ...l,
      items: l.items.map((it) => {
        if (it.t === "ayah") {
          const name = word === null ? undefined : t.ends[word];
          return name ? { ...it, pause: { mark: signOf(t, name), at: 0 } } : it;
        }
        if (it.t !== "word") return it;
        const text = it.text ?? it.hafs;
        if (text == null) return it;
        word = base(it.slot);
        const name = t.words[it.slot] ?? (last.get(word) === it && !circled.has(word) ? t.ends[word] : undefined);
        if (name === undefined) return it;
        const { pause: own, ...bare } = it, mark = signOf(t, name);
        return mark ? { ...bare, pause: { mark, at: own?.at ?? Array.from(text).length } } : bare;
      }),
    }),
  };
}

/** `signsBefore` of the print's: undefined where the word before has the text's own sign, or none (`Beside.beforeSigns`). */
export function printBefore(view: Pick<PageView, "lines">, t: PrintSigns): Pick<Pause, "mark"> | null | undefined {
  const word = wordBefore(view), name = word === null ? undefined : t.words[word] ?? t.ends[word];
  if (name === undefined) return undefined;
  return name ? { mark: signOf(t, name) } : null;
}

/** Whether a page shown so has the 16-line print's signs: that layout's pages with the app's own set; not free text. */
export const usesPrint = (layout: string, indopak: boolean, free: boolean): boolean => layout === "indopak16" && !indopak && !free;

/** The signs a page has in place of its own, and those after the word before it. */
export interface SignsShown {
  put<V extends PageView>(view: V): V;
  before(view: Pick<PageView, "rawi" | "lines">): Pick<Pause, "mark"> | null | undefined;
}
/** The Indo-Pak set's where `indopak` is its table, else the print's on its pages (`usesPrint`); null: the text's own. */
export function signsShown(layout: string, indopak: PauseTable | null, print: PrintSigns | null, free: boolean): SignsShown | null {
  if (indopak) return { put: (v) => withPauseSigns(v, indopak), before: (v) => signsBefore(v, indopak) };
  if (print && usesPrint(layout, false, free)) return { put: (v) => withPrintSigns(v, print), before: (v) => printBefore(v, print) };
  return null;
}
