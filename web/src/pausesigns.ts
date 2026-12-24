/**
 * The pause signs of the 13-line Indo-Pak muṣḥaf in place of the app's own (the Madinah print's, which the page packs carry):
 * a setting of the reader's, for either layout and either script. An edition mark set like the rukūʿ marks: one table by
 * spine word id (data/layout/pause_indopak13.json, src/pause_table.ts), the same for every rāwī but for the word saktah, which
 * is Ḥafṣ's alone (`hafs_only`).
 *
 * Where a word's signs stand is the rāwī's own page: over the circle where his count ends an āyah after the word, else after
 * the word. So at an āyah end that only another count has, the print's sign for that (`five`) is left out where the
 * circle is drawn, and where he has no circle at one of the print's own, its signs stand after the word.
 */
import type { PageView, Pause } from "./layout.ts";
import { PAUSE_SIGN_NAMES, type PauseSignName } from "./pause_shapes.ts";

export interface PauseTable {
  /** Word → the names of the signs after it, the lowest first. */
  words: Readonly<Record<string, string>>;
  /** Word → the names of the signs over the circle of the āyah it ends. */
  ends: Readonly<Record<string, string>>;
  /** The names of the signs that only Ḥafṣ's pages have. */
  hafs_only: readonly string[];
}

/** The spine word a slot belongs to (an added word has a letter after its number). */
const base = (slot: string) => slot.replace(/[a-h]$/, "");

/** The signs at a word on a page of `rawi`, over a circle or not; undefined for none. */
function signsAt(t: PauseTable, rawi: string, slot: string, circle: boolean): string | undefined {
  const names = (t.words[slot] ?? t.ends[slot])?.split(" ").filter((n) => !(circle && n === "five") && (rawi === "hafs" || !t.hafs_only.includes(n)));
  return names?.length ? names.map((n) => String.fromCodePoint(PAUSE_SIGN_NAMES[n as PauseSignName])).join("") : undefined;
}

/** The view with the table's signs in place of its own. */
export function withPauseSigns<V extends PageView>(view: V, t: PauseTable): V {
  // the last word of each spine word on the page, and the words an āyah's circle follows
  const last = new Map<string, unknown>(), circled = new Set<string>();
  let word: string | null = null;
  for (const l of view.lines) if (l.type === "text") for (const it of l.items) {
    if (it.t === "word" && (it.text ?? it.hafs) != null) last.set((word = base(it.slot)), it);
    else if (it.t === "ayah" && word !== null) circled.add(word);
  }
  word = null;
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

/** The table's signs after the word before the page's first, where that word is of the same āyah (`Beside.beforeSigns`). */
export function signsBefore(view: Pick<PageView, "rawi" | "lines">, t: PauseTable): Pick<Pause, "mark"> | null {
  for (const l of view.lines) if (l.type === "text") for (const it of l.items) {
    if (it.t === "hizb" || it.t === "ayah") continue;
    const [s, a, w] = base(it.slot).split(":").map(Number), mark = signsAt(t, view.rawi, `${s}:${a}:${w - 1}`, false);
    return mark ? { mark } : null;
  }
  return null;
}
