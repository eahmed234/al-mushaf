/**
 * The madd length read, shown by the sign (on in the reader for a rāwī with madd data, src/madd_reader.ts):
 * qaṣr no maddah, tawassuṭ the maddah (form A), ṭūl a second form (B, the ṭūl sign of src/madd_shapes.ts). The sign follows the length read, not the madd's kind: a place read with
 * tawassuṭ or ṭūl gets A or B where the text has no maddah, a place read with qaṣr shows none.
 *
 * Nothing here decides a reading. The places are the view's own rules (category and wajh, for the chosen options); the
 * letter each sign sits on is engine/src/madd_place.rs's (a stated rule per kind, checked against the maddah the texts
 * already carry), published per page as the madd data (engine/src/madd_data.rs, src/madd_data.ts) with the lengths it maps:
 * the reading names the decision of 2026-11-25 gives a number for (docs/decisions.md: qaṣr 1, tawassuṭ 2, ṭūl 3 alifs). A name with no number (a
 * ṣilah's own) is left as the text has it. A row with no rule (`i` null) is a length no rule of the word names: the lāzim's, and
 * the munfaṣil's on the ṣilah of the plural mīm. The ʿāriḍ (a stop's length) is left out of the page.
 *
 * `maddView` rewrites a resolved view's words (the maddah taken off or put on, the code-point ranges moved) and marks
 * each form-B maddah (`maddB`); `layoutPage` with `maddSign` draws those as the ṭūl sign (src/madd_shapes.ts) in the
 * maddah's place. A word with no row for its text (a stop form's) is left as its text has it.
 *
 * The same data places two rules of a letter's sound (`SOUND_SIGNS`): a lām read with taghlīẓ (`thick`) and a rāʾ read with
 * tarqīq (`thin`), which `layoutPage` with `squares` draws a full and an empty square under.
 */
import type { PageView } from "./layout.ts";

export const MADDAH = "ٓ";
export interface MaddRow { i: number | null; cat: string; wajh: string; cp: [number, number] | null }
/** One page of the madd data (engine/src/madd_data.rs): per slot, per word text, the word's madd rules and their letter. */
export interface MaddSide { alifs: Record<string, number>; places: Record<string, Record<string, MaddRow[]>> }

/** The kinds whose length the sign shows (their wujūh are lengths). The ʿāriḍ (a stop's length) is one but is not
 *  drawn (ruled 2026-12-04): its placement stays in the side file. */
export const GRADED: ReadonlySet<string> = new Set(["badal", "munfasil", "muttasil", "muttasil_isqat", "lin_hamz", "madd_lazim_haraka", "madd_lazim_lin", "madd_lazim"]);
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
  if (!GRADED.has(cat) || !Object.hasOwn(alifs, wajh)) return null;
  return ({ 1: "none", 2: "A", 3: "B" } as Record<number, Length>)[alifs[wajh]] ?? null;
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

/** The view with every graded madd place's maddah as its length says, the form-B maddahs marked (`maddB`), and the letters
 *  that take a square (`thick`, `thin`). */
export function maddView(view: PageView, side: MaddSide): { view: PageView; placed: MaddPlaced[] } {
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
      // the squares' letters, on the text as it came (`edit` moves them with it)
      rules.forEach((r, i) => {
        const s = Object.hasOwn(SOUND_SIGNS, r.cat) ? SOUND_SIGNS[r.cat] : null;
        const cp = s?.wajh === r.wajh ? rows.find((x) => x.i === i && x.cat === r.cat)?.cp : null;
        if (s && cp) w = { ...w, [s.field]: [...(w[s.field] ?? []), cp] };
      });
      // the word's madd rules, right to left in the text so an edit never moves a letter still to come
      const todo: { row: MaddRow; cat: string; wajh: string }[] = [];
      rules.forEach((r, i) => {
        if (!MADD_CATS.has(r.cat)) return;
        const row = rows.find((x) => x.i === i && x.cat === r.cat);
        if (!row) { placed.push({ slot: w.slot, cat: r.cat, wajh: r.wajh, form: "no side row" }); return; }
        todo.push({ row, cat: r.cat, wajh: r.wajh });
      });
      for (const row of rows) if (row.i === null) todo.push({ row, cat: row.cat, wajh: row.wajh });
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
        let end = b;
        if (m < 0 && letter[0] !== "آ") { w = edit(w, b, MADDAH); end = b + 1; }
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
