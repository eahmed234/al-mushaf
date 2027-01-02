/**
 * The madd length read, shown by the sign (on in the reader for a rāwī with madd data, src/madd_reader.ts):
 * qaṣr no maddah, tawassuṭ the maddah (form A), ṭūl a second form (B, the ṭūl sign of src/madd_shapes.ts). The sign follows the length read, not the madd's kind: a place read with
 * tawassuṭ or ṭūl gets A or B where the text has no maddah, a place read with qaṣr shows none.
 *
 * Nothing here decides a reading. The places are the view's own rules (category and wajh, for the chosen options); the
 * letter each sign sits on is engine/src/madd_place.rs's (a stated rule per kind, checked against the maddah the texts
 * already carry), published per page as the madd data (`MaddSide`; engine/src/madd_data.rs) with the lengths it maps:
 * the reading names the decision of 2026-11-25 gives a number for (docs/decisions.md: qaṣr 1, tawassuṭ 2, ṭūl 3 alifs). A name with no number (a
 * ṣilah's own) is left as the text has it. A row with no rule (`i` null) is a length no rule of the word names: the lāzim's, and
 * the munfaṣil's on the ṣilah of the plural mīm. The ʿāriḍ (a stop's length) is left out of the page.
 *
 * `maddView` rewrites a resolved view's words (the maddah taken off or put on, the code-point ranges moved) and marks
 * each form-B maddah (`maddB`); `layoutPage` with `maddSign` draws those as the ṭūl sign (src/madd_shapes.ts) in the
 * maddah's place. The data has the page's words and the texts its stops write otherwise: a word stopped on that is written as
 * the page writes it takes its letters from the page's rows (`rowFinder`), one written otherwise from rows of its own. A
 * munfaṣil's maddah at the word's end is taken off at a stop (`parted`). A text that two forms write with two lengths (an
 * ibdāl with madd and with tawassuṭ) has no row for that letter, and is left as it is.
 *
 * The same data places two rules of a letter's sound (`SOUND_SIGNS`): a lām read with taghlīẓ (`thick`) and a rāʾ read with
 * tarqīq (`thin`), which `layoutPage` with `squares` draws a full and an empty square under.
 */
import type { PageView } from "./layout/types.ts";
import { LAM_HAMZAH_ALIF } from "./shape.ts";

export const MADDAH = "ٓ";
/** A word of a view with its lengths signed, as text to read, copy or send: a length's own maddah after the one of أٓ (`maddView`)
 *  is for the drawing alone. */
export const asSpelt = (text: string): string => text.replace(/\u0653{2}/gu, MADDAH);
export interface MaddRow { i: number | null; cat: string; wajh: string; cp: [number, number] | null }
/** One page of the madd data (engine/src/madd_data.rs): per slot, per word text, the word's madd rules and their letter. */
export interface MaddSide { alifs: Record<string, number>; places: Record<string, Record<string, MaddRow[]>> }

/** The kinds whose length the sign shows (their wujūh are lengths). The ʿāriḍ (a stop's length) is one but is not
 *  drawn (ruled 2026-12-04): its placement stays in the side file. */
export const GRADED: ReadonlySet<string> = new Set(["badal", "munfasil", "muttasil", "muttasil_isqat", "lin_hamz", "madd_lazim_haraka", "madd_lazim_lin", "madd_lazim", "kabir_madd", "kabir_madd_kasr", "kabir_madd_damm"]);
/** Every madd kind: their bars are not drawn with the signs on. */
export const MADD_CATS: ReadonlySet<string> = new Set([...GRADED, "madd_arid", "silah_mim_hamza"]);

/** The rules that put a square under their letter, by the reading that does: the word's field its letters go in. The other
 *  reading of each (the lām's tarqīq, the rāʾ's tafkhīm) is not signed, but for one lām (`lightLamAt`). */
export const SOUND_SIGNS: Readonly<Record<string, { wajh: string; field: "thick" | "thin" }>> = {
  taghliz_lam: { wajh: "taghliz", field: "thick" }, tarqiq_ra: { wajh: "tarqiq", field: "thin" },
};

/** al-lāt stopped on with a hāʾ (al-Kisāʾī's two: wafi 180) is written as the divine Name but for the small alif, and its lām is
 *  light: the empty square of tarqīq stands under that lām, the second (docs/decisions.md, "Squares for the lām and the rāʾ").
 *  It is read off the word as drawn, so it needs no madd data and no rule of the engine's. */
export const LIGHT_LAM_SLOT = "53:19:2";
/** The code point of that lām in the word's `text`, in either script; null for any other word, and for this one unstopped or
 *  stopped with its tāʾ. */
export function lightLamAt(slot: string, text: string): number | null {
  if (slot !== LIGHT_LAM_SLOT) return null;
  const letters = Array.from(text).map((c, i) => [c, i] as const).filter(([c]) => /\p{Lo}/u.test(c));
  return letters.at(-1)?.[0] === "\u0647" ? letters.filter(([c]) => c === "\u0644")[1]?.[1] ?? null : null;
}

export type Length = "none" | "A" | "B";
/** The sign a length gives: 1 alif none, 2 A, 3 B; null where the reading name has no number in `alifs`. */
export function formOf(alifs: Record<string, number>, cat: string, wajh: string): Length | null {
  // (a wajh of two parts, `qasr+idgham_ishmam`: the one that is a length)
  const len = GRADED.has(cat) ? wajh.split("+").find((w) => Object.hasOwn(alifs, w)) : undefined;
  return len === undefined ? null : ({ 1: "none", 2: "A", 3: "B" } as Record<number, Length>)[alifs[len]] ?? null;
}

export interface MaddPlaced {
  slot: string; cat: string; wajh: string;
  /** What was drawn: a length, or why nothing was ("unmapped": no number for the name; "no letter": the rule found
   *  none; "hamzah": a qaṣr place whose maddah writes the hamzah's alif, آ / أٓ, kept; "ʿāriḍ": left off the page;
   *  "overlap": another rule of the word gives a longer length to the same letter, which is the one drawn). */
  form: Length | "unmapped" | "no letter" | "hamzah" | "ʿāriḍ" | "no side row" | "overlap";
  /** The letter's [start, end) code points in the rewritten text. */
  cp?: [number, number];
}

type Range = [number, number];
type W = { t: "word"; slot: string; text: string | null; marks?: { rule: number; cp: Range[] }[]; diff?: Range[]; dot?: Range[];
  pause?: { mark: string; at: number }; sajdah?: number; maddB?: Range[]; thick?: Range[]; thin?: Range[]; [k: string]: unknown };

/** The word with the code point at `q` deleted (`ins` null) or `ins` inserted before `q`; every range and index moved. */
function edit(w: W, q: number, ins: string | null): W {
  const cps = Array.from(w.text!);
  if (ins === null) cps.splice(q, 1); else cps.splice(q, 0, ins);
  const f = ins === null ? (x: number) => (x > q ? x - 1 : x) : (x: number) => (x >= q ? x + 1 : x);
  const mv = (rs: readonly Range[]) => rs.map(([a, b]) => [f(a), f(b)] as Range);
  const out: W = { ...w, text: cps.join("") };
  if (w.marks) out.marks = w.marks.map((m) => ({ ...m, cp: mv(m.cp) }));
  for (const k of ["diff", "dot", "maddB", "thick", "thin"] as const) if (w[k]) out[k] = mv(w[k]!);
  if (w.pause) out.pause = { ...w.pause, at: f(w.pause.at) };
  if (w.sajdah !== undefined) out.sajdah = f(w.sajdah);
  return out;
}

const HAMZAH_ALIF = /^[آأ]/u;

/** `on: false`: a row is found by its rule's number alone (the broken input of web/test/madd.test.ts). */
export const BY_KIND = { on: true };
/** The row of the word's `i`th rule: the one of its number and kind. A word stopped on may be written as the page writes it
 *  and have fewer rules (the munfaṣil's gone, a ṣilah's), so that they are numbered anew: then the row is found by the rule's
 *  place among the word's rules of its kind, where the word has as many of them as the rows name letters for it. */
function rowFinder(rows: readonly MaddRow[], rules: readonly { cat: string }[]): (i: number) => MaddRow | undefined {
  return (i) => {
    const cat = rules[i].cat, own = rows.find((x) => x.i === i && x.cat === cat);
    if (own || !BY_KIND.on) return own;
    const letters = new Map<string, MaddRow>();
    for (const x of rows) if (x.cat === cat && x.i !== null && x.cp && !letters.has(String(x.cp))) letters.set(String(x.cp), x);
    const same = rules.flatMap((r, k) => (r.cat === cat ? [k] : []));
    return letters.size === same.length ? [...letters.values()].sort((a, b) => a.cp![0] - b.cp![0])[same.indexOf(i)] : undefined;
  };
}

/** A hamzah as a word writes one: its letters, the hamzah above or below a seat, and the dot of tas-hīl in its place. */
const HAMZAH_WRITTEN = /[\u0621-\u0626\u0654\u0655\u065c\u06ec]/u;
const HAMZAH_BEFORE = /[\u0621-\u0626\u0654\u0655\u065c\u06ec][\p{M}\u0640]*$/u;
/** `on: false`: a word stopped on keeps the maddah its text has for a munfaṣil (the broken input of web/test/madd.test.ts). */
export const PARTED = { on: true };
/** The letters of a word stopped on that the page reads as a munfaṣil and the stop does not, each with what it is read as
 *  there: the rows name them, and no hamzah follows in the word (that of يَٰٓأَيُّهَا is met at a stop too, and the stopped word
 *  keeps its rule). A letter after a hamzah whose badal the rows do not place (`badal`: its length) is
 *  that badal (رَءَآ: budur 156); any other is read short. `texts`: the slot's rows by the word's text; a word written
 *  otherwise at the stop has the letter where its text ends as a row's does from that letter on. */
function parted(text: string, texts: Readonly<Record<string, readonly MaddRow[]>>, badal: string | undefined): { row: MaddRow; cat: string; wajh: string }[] {
  const out = new Map<number, { row: MaddRow; cat: string; wajh: string }>(), length = Array.from(text).length;
  for (const [of, rows] of Object.entries(texts)) for (const x of rows) {
    if (x.cat !== "munfasil" || x.i === null || !x.cp) continue;
    const cps = Array.from(of), [a, b] = x.cp, tail = cps.slice(a).join("");
    if (HAMZAH_WRITTEN.test(cps.slice(b).join("")) || (of !== text && !text.endsWith(tail))) continue;
    const at = of === text ? a : length - (cps.length - a), row: MaddRow = { ...x, cp: [at, at + b - a] };
    out.set(at, badal !== undefined && HAMZAH_BEFORE.test(Array.from(text).slice(0, at).join("")) ? { row, cat: "badal", wajh: badal } : { row, cat: "munfasil", wajh: "qasr" });
  }
  return [...out.values()];
}

/** The view with every graded madd place's maddah as its length says, the form-B maddahs marked (`maddB`), and the letters
 *  that take a square (`thick`, `thin`). `stopped`: the slots of the words the view draws stopped on. */
export function maddView(view: PageView, side: MaddSide, stopped: ReadonlySet<string> = new Set()): { view: PageView; placed: MaddPlaced[] } {
  const bySlot = new Map<string, PageView["rules"]>();
  for (const r of view.rules) bySlot.set(r.slot, [...(bySlot.get(r.slot) ?? []), r]);
  const placed: MaddPlaced[] = [];
  const lines = view.lines.map((ln) => {
    if (ln.type !== "text") return ln;
    const items = ln.items.map((it0) => {
      if (it0.t !== "word" || it0.text == null) return it0;
      let w = it0 as unknown as W;
      const rules = bySlot.get(w.slot) ?? [];
      const rows = side.places[w.slot]?.[w.text!] ?? [];
      // at a stop the hamzah after the word is not reached: the rows of a munfaṣil at its end are no rule's of the stopped word
      const apart = (badal?: string) => (PARTED.on && stopped.has(w.slot) ? parted(w.text!, side.places[w.slot] ?? {}, badal) : []);
      const ends = new Set(apart().map((x) => x.row.cp![0]));
      const rowOf = rowFinder(rows.filter((x) => x.cat !== "munfasil" || !x.cp || !ends.has(x.cp[0])), rules);
      // the squares' letters, on the text as it came (`edit` moves them with it)
      rules.forEach((r, i) => {
        const s = Object.hasOwn(SOUND_SIGNS, r.cat) ? SOUND_SIGNS[r.cat] : null;
        const cp = s?.wajh === r.wajh ? rowOf(i)?.cp : null;
        if (s && cp) w = { ...w, [s.field]: [...(w[s.field] ?? []), cp] };
      });
      // the word's madd rules, right to left in the text so an edit never moves a letter still to come
      const todo: { row: MaddRow; cat: string; wajh: string }[] = [];
      rules.forEach((r, i) => {
        if (!MADD_CATS.has(r.cat)) return;
        const row = rowOf(i);
        if (!row) { placed.push({ slot: w.slot, cat: r.cat, wajh: r.wajh, form: "no side row" }); return; }
        todo.push({ row, cat: r.cat, wajh: r.wajh });
      });
      // (a length no rule names, where no rule of the word as it is read here has the letter)
      const has = (cp?: readonly number[] | null) => todo.some((t) => t.row.cp && cp && t.row.cp[0] === cp[0] && GRADED.has(t.cat));
      for (const row of rows) if (row.i === null && !has(row.cp)) todo.push({ row, cat: row.cat, wajh: row.wajh });
      todo.push(...apart(rules.find((r, i) => r.cat === "badal" && !rowOf(i))?.wajh).filter((x) => !has(x.row.cp)));
      todo.sort((a, b) => (b.row.cp?.[0] ?? -1) - (a.row.cp?.[0] ?? -1));
      // two rules of one word that give different lengths to overlapping letters (a qaṣr badal and a ṭūl muttasil on one
      // alif: 4:54:11, 53:31:10 ...): one sign can stand there, so the longer length is drawn and the shorter rule is left
      // (its edit would be made on the longer one's moved text, and the sign would land on a neighbour)
      const rank = { none: 0, A: 1, B: 2 } as const;
      const lens = todo.map((t) => (t.cat === "madd_arid" || !t.row.cp ? null : formOf(side.alifs, t.cat, t.wajh)));
      const shorter = new Set(todo.filter((x, i) => todo.some((y, j) => j !== i && lens[i] !== null && lens[j] !== null && rank[lens[j]!] > rank[lens[i]!]
        && x.row.cp![0] < y.row.cp![1] && y.row.cp![0] < x.row.cp![1])));
      for (const t of todo) {
        const { row, cat, wajh } = t;
        const base = { slot: w.slot, cat, wajh };
        if (cat === "madd_arid") { placed.push({ ...base, form: "ʿāriḍ" }); continue; }
        const f = formOf(side.alifs, cat, wajh);
        if (f === null) { placed.push({ ...base, form: "unmapped" }); continue; }
        if (!row.cp) { placed.push({ ...base, form: "no letter" }); continue; }
        if (shorter.has(t)) { placed.push({ ...base, form: "overlap" }); continue; }
        const [a, b] = row.cp;
        const letter = Array.from(w.text!).slice(a, b);
        const m = letter.indexOf(MADDAH);
        if (f === "none") {
          if (m < 0) { placed.push({ ...base, form: "none", cp: [a, b] }); continue; }
          if (HAMZAH_ALIF.test(letter[0])) { placed.push({ ...base, form: "hamzah", cp: [a, b] }); continue; }
          w = edit(w, a + m, null);
          placed.push({ ...base, form: "none", cp: [a, b - 1] });
          continue;
        }
        // (آ carries its maddah in its one code point: the font draws it as the alif's glyph and the maddah's)
        // (the maddah of أٓ is the spelling of the hamzah's alif, drawn as no maddah: the length's is a second one, src/shape.ts
        // `LAM_HAMZAH_ALIF`)
        let end = b;
        if (LAM_HAMZAH_ALIF.on && letter[0] === "أ" ? letter.filter((c) => c === MADDAH).length < 2 : m < 0 && letter[0] !== "آ") { w = edit(w, b, MADDAH); end = b + 1; }
        // (the letter's range: HarfBuzz gives the maddah's glyph the cluster of its letter, not its own code point)
        if (f === "B") w = { ...w, maddB: [...(w.maddB ?? []), [a, end]] };
        placed.push({ ...base, form: f, cp: [a, end] });
      }
      return w as unknown as typeof it0;
    });
    return { ...ln, items };
  });
  return { view: { ...view, lines }, placed };
}
