/** The signs drawn for a dot or over a letter (`SIGN_FORMS`, `overSigns`): which glyph, on which letter, from the text and the rules. */
import { type Shaper, SIGN_GLYPH } from "../shape.ts";
import { ALIF, WAW, TATWEEL, ALIF_MAQSURA, DOT_SIGN, DAGGER, IMALA, isImala, letterIndex, SMALL_SIN, DAMMA } from "./chars.ts";
import { type Piece, SAJDAH_SIGN, type Item, type ViewRule, type PageView } from "./types.ts";

/** A word's pieces with its sajdah sign drawn empty: a sajdah of thanks (`thanks` on the item). */
export const thanksSign = (shaper: Shaper, ps: readonly Piece[]): Piece[] => {
  const g = shaper.glyphOf(SAJDAH_SIGN.codePointAt(0)!);
  return ps.map((p) => (p.g === g ? { ...p, g: SIGN_GLYPH.sajdahThanks } : p));
};

/** The signs a dot stood for, drawn apart (ruled 2026-12-17 and 2026-12-24, decisions.md; outlines in shape.ts `SIGN_GLYPH`):
 *  - the eased hamzah (tas-hīl), for every rāwī, at a stop and in waṣl: a full diamond wherever the round dot was,
 *    U+06EC over an alif, a wāw or a small alif, on a kashida (the standing dot), under a yāʾ seat (drawn as U+065C,
 *    `easedYa`), and U+065C under a bare alif that carries no U+06EC (a kasr hamzah's tas-hīl, `DOT_BELOW`);
 *  - imālah kubrā: the font's full dot (U+065C; KFGQPC's U+06EA);
 *  - taqlīl (imālah ṣughrā): an empty dot, where the item's `taqlil` covers the sign.
 *  - ishmām and ikhtilās: an empty diamond over the letter. U+06EC on any letter that is no hamzah's seat is theirs (تَأۡمَ۬نَّا
 *    12:11:6, the one word whose text has it); every other place gets its sign from the rule (`overSigns`). Where a
 *  bare alif carries both U+06EC and U+065C (رٜاٜ۬ىٰ 53:11:5 at Ḥamzah's stop) the U+065C is the imālah. The forms are
 *  set on the shaped glyphs before any placement, so every rule measures the outline drawn. `on: false` draws the
 *  font's dots (the broken input of web/test/sign_forms.test.ts). */
export const SIGN_FORMS = { on: true };
/** U+06EC over this letter is an eased hamzah's: its seat (an alif, a wāw, a yāʾ, a kashida) or a small alif. */
const onSeat = (base: number, dagger: boolean) => dagger || base === ALIF || base === WAW || base === TATWEEL || base === 0x064a || base === ALIF_MAQSURA;
/** Code-point index → the `SIGN_GLYPH` it is drawn as (`SIGN_FORMS`). */
export function signForms(cps: readonly string[], letter: readonly number[], taqlil: readonly (readonly [number, number])[] = []): Map<number, number> {
  const out = new Map<number, number>();
  if (!SIGN_FORMS.on) return out;
  cps.forEach((c, j) => {
    const cp = c.codePointAt(0)!, b = letter.indexOf(letter[j]), bc = cps[b].codePointAt(0)!;
    if (j === b) return;
    const has = (v: number) => cps.some((m, k) => letter[k] === letter[j] && m.codePointAt(0) === v);
    if (cp === DOT_SIGN) {
      if (bc === 0x064a || bc === ALIF_MAQSURA) out.set(j, SIGN_GLYPH.diamondLow);
      else out.set(j, onSeat(bc, has(DAGGER)) ? SIGN_GLYPH.diamond : SIGN_GLYPH.diamondOpen);
    } else if (cp === IMALA && bc === ALIF && !has(DOT_SIGN)) out.set(j, SIGN_GLYPH.diamondLow);
    else if (isImala(c) && taqlil.some(([s, e]) => j >= s && j < e)) out.set(j, SIGN_GLYPH.ring);
  });
  return out;
}
/** An imālah rule's value read as taqlīl (data/statements: `taqlil`; the verb رأى's `taqlil_both`), and as imālah. */
const TAQLIL = /^taqlil(_|$)/u, IMALA_VALUE = /^(imala|taqlil)(_|$)/u;
/** Each imālah sign of the word (U+065C, U+06EA; not the eased hamzah's U+065C under a bare alif, `signForms`) → its
 *  value: that of the narrowest mark over it whose rule's value is an imālah's (`IMALA_VALUE`; another rule's mark over
 *  the same letter says nothing); with no such mark, the value of the word's own rules (`own`, the view's rules of its
 *  slot) where they give one imālah value: a rule marks only the letters its value reads unlike Ḥafṣ's (engine/src/page.rs),
 *  so Ḥafṣ's imālah of 11:41:6, and a rāwī who reads it as he does, has no mark. Undefined where neither gives a
 *  value (drawn as the full dot; web/test/sign_values.test.ts holds every pack sign to having one). */
export function signValues(it: Item, rules: ReadonlyMap<number, Pick<ViewRule, "wajh">>,
  own: readonly Pick<ViewRule, "wajh">[] = []): Map<number, string | undefined> {
  const out = new Map<number, string | undefined>();
  if (it.t !== "word" || it.text == null) return out;
  const cps = Array.from(it.text), letter = letterIndex(cps);
  const ownValues = [...new Set(own.map((r) => r.wajh).filter((w) => IMALA_VALUE.test(w)))];
  const whole = ownValues.length === 1 ? ownValues[0] : undefined;
  cps.forEach((c, j) => {
    if (!isImala(c)) return;
    const b = letter.indexOf(letter[j]);
    if (cps[b].codePointAt(0) === ALIF && c.codePointAt(0) === IMALA && !cps.some((m, k) => letter[k] === letter[j] && m.codePointAt(0) === DOT_SIGN)) return;
    let best: { n: number; wajh: string } | undefined;
    for (const m of it.marks ?? []) {
      const wajh = rules.get(m.rule)?.wajh;
      if (!wajh || !IMALA_VALUE.test(wajh)) continue;
      for (const [s, e] of m.cp) if (j >= s && j < e && (!best || e - s < best.n)) best = { n: e - s, wajh };
    }
    out.set(j, best?.wajh ?? whole);
  });
  return out;
}
/** The word's imālah signs read as taqlīl (`signValues`). From the value alone, so an option switched in the app, a stop
 *  form and a word with both kinds follow it. */
export function taqlilOf(it: Item, rules: ReadonlyMap<number, Pick<ViewRule, "wajh">>,
  own: readonly Pick<ViewRule, "wajh">[] = []): [number, number][] | undefined {
  if (it.t !== "word" || it.text == null) return undefined;
  const out: [number, number][] = [];
  for (const [j, wajh] of signValues(it, rules, own)) if (wajh && TAQLIL.test(wajh)) out.push([j, j + 1]);
  return out.length ? out : undefined;
}
/** The farsh features drawn as the empty diamond over their letter: what the letters cannot show. */
export const MIXED: ReadonlySet<string> = new Set(["ishmam", "ikhtilas"]);
/** The sakt before a hamzah (Ḥamzah's, and a reading beside the twenty): the rules, read `sakt`, drawn as the small sīn over
 *  the letter they stop on. */
export const SAKT_RULES: ReadonlySet<string> = new Set(["sakt_al", "sakt_mafsul", "sakt_mawsul"]);
const SAKIN = new Set([0x06e1, 0x0652]), FATHATAN = 0x064b;
// (the IndoPak spelling writes the hamzah on an alif as the alif with its vowel)
const HAMZAT = /^(?:[ءأإؤئآ]|.\p{Mn}*[\u0654\u0655]|ا\p{Mn}*[\u064b-\u0650\u0656\u0657\u0670])/u;
/** The code point of the letter a sakt is made on, -1 where its rule finds none. `sakt_al` (the article's lām, the yāʾ of شيء):
 *  the first letter with a sukūn right before a hamzah. `sakt_mawsul` (inside a word): the same letter. `sakt_mafsul`: the word's last, before a letter written and
 *  not read: a silent alif (2:14:8; the IndoPak script gives it no sign), or the alif or ى after a fatḥ tanwīn (2:126:7). */
export function saktLetter(cps: readonly string[], cat: string): number {
  const letter = letterIndex(cps), n = letter.length ? letter[letter.length - 1] + 1 : 0;
  const of = (k: number) => cps.filter((_, j) => letter[j] === k);
  if (cat === "sakt_al" || cat === "sakt_mawsul") {
    for (let k = 0; k + 1 < n; k++) if (of(k).some((c) => SAKIN.has(c.codePointAt(0)!)) && HAMZAT.test(of(k + 1).join(""))) return letter.indexOf(k);
    return -1;
  }
  const last = of(n - 1).map((c) => c.codePointAt(0)!), seat = last[0] === ALIF || last[0] === ALIF_MAQSURA;
  const silent = n > 1 && seat && !last.includes(FATHATAN) && of(n - 2).some((c) => SAKIN.has(c.codePointAt(0)!) || c.codePointAt(0) === FATHATAN);
  return n ? letter.indexOf(silent ? n - 2 : n - 1) : -1;
}
/** A tanwīn before a sākin, its nūn read with ḍammah: drawn as a small ḍammah on the tanwīn's strokes (`TANWIN_DAMM`). */
const TANWIN_RULE = "iltiqa_sakinayn_tanwin";
/** The code point of the word's tanwīn of fatḥ or kasr, -1 where it is written without one: at a stop, and where the IndoPak script
 *  writes the nūn before the next word (14:26:5), which has its own ḍammah there. */
export const tanwinAt = (cps: readonly string[]): number => cps.findLastIndex((c) => c === "\u064b" || c === "\u064d");
/** The font's glyphs among the signs over a letter: the small sīn, the ḍammah. */
export const overFont = (shaper: Pick<Shaper, "glyphOf">) => ({ sin: shaper.glyphOf(SMALL_SIN), damma: shaper.glyphOf(DAMMA) });
/** The signs drawn over a word's letters that its text does not write, from its rules: the glyph, the code point of its letter,
 *  and the rule. `ofWord`: the rules of the word's slot. Ishmām and ikhtilās stand on the letter their mark names (a
 *  word whose text writes the sign itself, 12:11:6, keeps the one it has); the sakt on `saktLetter`'s; the small ḍammah on the
 *  tanwīn itself (`tanwin`). */
export function overSigns(font: ReturnType<typeof overFont>, text: string, marks: readonly { rule: number; cp: [number, number][] }[], ofWord: readonly ViewRule[]): { g: number; at: number; rule: number; tanwin?: true }[] {
  if (!SIGN_FORMS.on) return [];
  const { sin, damma } = font, cps = Array.from(text), out: ReturnType<typeof overSigns> = [];
  for (const r of ofWord) {
    if (r.cat === TANWIN_RULE && r.wajh === "damm" && damma !== undefined) {
      const at = tanwinAt(cps);
      if (at >= 0) out.push({ g: damma, at, rule: r.id, tanwin: true });
    }
    if (SAKT_RULES.has(r.cat) && r.wajh === "sakt" && sin !== undefined) {
      const at = saktLetter(cps, r.cat);
      if (at >= 0) out.push({ g: sin, at, rule: r.id });
    }
    if (r.cat === "farsh_feature" && MIXED.has(r.wajh)) {
      const letter = letterIndex(cps);
      if ([...signForms(cps, letter).values()].includes(SIGN_GLYPH.diamondOpen)) continue;
      for (const [a] of marks.find((m) => m.rule === r.id)?.cp ?? []) out.push({ g: SIGN_GLYPH.diamondOpen, at: a, rule: r.id });
    }
  }
  return out;
}
/** The view with each word's `taqlil` set (`taqlilOf`); the view itself is not changed. */
export function withSignForms<V extends Pick<PageView, "lines" | "rules">>(view: V): V {
  const rules = new Map(view.rules.map((r) => [r.id, r]));
  const bySlot = new Map<string, ViewRule[]>();
  for (const r of view.rules) bySlot.set(r.slot, [...(bySlot.get(r.slot) ?? []), r]);
  return {
    ...view, lines: view.lines.map((l) => l.type !== "text" ? l : {
      ...l, items: l.items.map((it) => {
        const t = it.t === "word" ? taqlilOf(it, rules, bySlot.get(it.slot)) : undefined;
        return t ? { ...it, taqlil: t } : it;
      }),
    }),
  };
}
