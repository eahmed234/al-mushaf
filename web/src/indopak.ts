/**
 * The IndoPak script: a word of the page view written with the marks of the Indo-Pak muṣḥafs. The letters stay the rāwī's
 * own rasm, as the engine writes them; only the marks are rewritten, by one set of rules for every rāwī (docs/decisions.md,
 * "The IndoPak script"). Signs that script has none for (imālah, tas-hīl, ishmām, sakt) stay as they are.
 *
 * `respell(text, around)` gives the text and, for each of its code points, the code points of `text` it stands for, so a
 * rule's letters are found again (`Respelt.src`). What the marks of a word depend on beside its own text is `Around`: the
 * words read before and after it, and whether the reader stops between.
 *
 * The rules, in the order of the code:
 * - a round zero is not written, as those muṣḥafs leave a letter that is not read bare, but on a letter that the rāwī does not read
 *   and Ḥafṣ does (`unreadOwn`): there it is the small zero they have on an alif that would else be read; hamzat al-waṣl is a bare alif, with its vowel where the word is begun on (`opening`);
 *   a hamzah on or under an alif is not written, nor is its seat's; over a wāw or a yāʾ it is.
 * - fatḥah and a dagger alif are the dagger alif alone, over the letter before the wāw or yāʾ that carries it; hamzah,
 *   fatḥah and alif are an alif with the dagger alif; the lām of the divine name has one too.
 * - the small wāw and yāʾ of ṣilah are the inverted ḍammah and the standing kasrah.
 * - tanwīn has one form, whatever comes after it. Before hamzat al-waṣl it is its vowel, and a small nūn stands at the alif.
 * - every sākin letter has a sukūn: a letter of madd too, but where it is dropped before hamzat al-waṣl; and a letter merged
 *   into the next. A wāw or yāʾ that a nūn or tanwīn is merged into has a shaddah.
 * - the maddah of a hamzah or sukūn in the same word is the long one (U+089C); that of a hamzah in the next word is short,
 *   and not written before a stop. Where the reader shows the lengths (src/madd.ts) every maddah is the short form: the sign
 *   then says how long it is read, and the ṭūl sign is drawn in its place (`Beside.lengths`).
 */

import type { Item, Mark, PageView, ViewLine } from "./layout.ts";
import { INDOPAK, type FontConfig } from "./shape.ts";

/** What a word's marks depend on beside its own text. */
export interface Around {
  /** The text of the word before; null: there is none (a sūrah's first word). */
  before: string | null;
  /** The text of the word after; null: there is none. */
  after: string | null;
  /** The reader begins on this word: an āyah ends before it, or a sign to stop stands there. */
  begins: boolean;
  /** He stops on it. */
  stops: boolean;
  /** The names of a sūrah's opening letters are read apart: no name is merged into the next (iẓhār). */
  apart?: boolean;
  /** The tanwīn before this word is read with ḍammah before its sākin (the engine's `iltiqa_sakinayn_tanwin`). */
  damm?: boolean;
  /** The maddahs say how long each madd is read: all of them the short form (`Beside.lengths`). */
  lengths?: boolean;
  /** The madd the word ends with is read at a stop on it: its hamzah is the word's own, which the stop reads as its alif (`ownHamzah`,
   *  ٱلسَّمَآ). One before the next word's hamzah is not. */
  madd?: boolean;
  /** The round zeros of the text that are written, by their place in it: on a letter that this rāwī does not read and Ḥafṣ does
   *  (`unreadOwn`). */
  zeros?: readonly number[];
}

/** Whether a hamzah of the word itself follows its last maddah, in the text it has when joined. */
export function ownHamzah(joined: string | undefined): boolean {
  return joined !== undefined && /\u0653[^\u0653]*[\u0621\u0623-\u0626\u0654\u0655][^\u0653]*$/u.test(joined);
}

export interface Respelt {
  text: string;
  /** Per code point of `text`: the indices of the source's code points it stands for. */
  src: number[][];
}

const FATHATAN = 0x064b, DAMMATAN = 0x064c, KASRATAN = 0x064d, FATHA = 0x064e, DAMMA = 0x064f, KASRA = 0x0650;
const SHADDA = 0x0651, SUKUN = 0x0652, MADDA = 0x0653, HAMZA_ABOVE = 0x0654, HAMZA_BELOW = 0x0655, DAGGER = 0x0670;
const STANDING_KASRA = 0x0656, INVERTED_DAMMA = 0x0657, LONG_MADDA = 0x089c, NUN_KASRA = 0x08d9, CGJ = 0x034f, SMALL_ZERO = 0x06df;
/** The engine's own code points (KFGQPC's): its sukūn, its round zero, its open tanwīn, its small letters. */
const K = { sukun: 0x06e1, zero: 0x0652, bar: 0x06e0, line: 0x06e4, waw: 0x06e5, ya: 0x06e6, highYa: 0x06e7, nun: 0x06e8,
  mim: 0x06e2, lowMim: 0x06ed, sin: 0x06dc, dot: 0x06ec, imala: 0x065c, imalaHafs: 0x06ea };
const HIGH_WAW = 0x08f3;
const OPEN: Record<number, number> = { 0x0657: FATHATAN, 0x065e: DAMMATAN, 0x0656: KASRATAN };
const TANWIN_OF: Record<number, number> = { [FATHA]: FATHATAN, [DAMMA]: DAMMATAN, [KASRA]: KASRATAN };
const VOWEL_OF: Record<number, number> = { [FATHATAN]: FATHA, [DAMMATAN]: DAMMA, [KASRATAN]: KASRA };
const VOWELS = new Set([FATHATAN, DAMMATAN, KASRATAN, FATHA, DAMMA, KASRA]);

const ch = (c: string) => c.codePointAt(0)!;
const ALIF = ch("ا"), WASL = ch("ٱ"), HAMZA = ch("ء"), WAW = ch("و"), YA = ch("ي"), MAQSURA = ch("ى"), TATWEEL = 0x0640;
const LAM = ch("ل"), SEEN = ch("س"), HA = ch("ه"), MIM = ch("م"), NUN = ch("ن"), TA = ch("ت"), TAA = ch("ط");
const ON_ALIF = new Set([..."أإٱآ"].map(ch)), ON_WAW = ch("ؤ"), ON_YA = ch("ئ"), ALIF_HIGH = ch("أ"), ALIF_LOW = ch("إ");
/** The letters whose names have two letters, so that a surah's opening letters have a dagger alif on them. */
const TWO_LETTER_NAMES = new Set([..."حيطهر"].map(ch));

/** A letter of the source with its marks: the mark's code point → its place. */
interface Letter { c: number; i: number; m: Map<number, number> }

const isMark = (c: number) => (c >= 0x064b && c <= 0x065f) || c === DAGGER || (c >= 0x06d6 && c <= 0x06ed) || (c >= 0x08d3 && c <= 0x08ff) || c === LONG_MADDA || c === CGJ;

function letters(text: string, after?: [number, number][]): Letter[] {
  const out: Letter[] = [];
  Array.from(text).forEach((s, i) => {
    const c = ch(s), l = out[out.length - 1];
    if (l && after && AFTER_WORD(c)) after.push([c, i]);
    else if (l && isMark(c)) l.m.set(c, i);
    else out.push({ c, i, m: new Map() });
  });
  return out;
}
/** A pause sign of the text, or the sajdah's: no sign of the letter it is written after (src/layout/types.ts `drawnItem` writes it into the
 *  word). `respell` takes it out before the rules read the letter and writes it after all the letter's own, as the page does
 *  (`respellWord`): left among them it parts a maddah from its alif and holds a dagger alif on its yāʾ. */
const AFTER_WORD = (c: number) => (c >= 0x06d6 && c <= 0x06db) || c === 0x06e9;

/** Whether a word begins with hamzat al-waṣl. */
const onWasl = (t: string | null) => t !== null && ch(t[0] ?? " ") === WASL;
/** The tanwīn a word ends with, or its nūn with no sign on it, as the engine writes what is merged or hidden. */
const HELD = /(?:ن|[\u0657\u065e\u0656](?:[اى]\u0652?)?)$/u;
const PLAIN_TANWIN_END = /[\u064b-\u064d](?:[اى]\u0652?)?$/u;

/**
 * The vowel hamzat al-waṣl is begun with (wafi 214-216, on the vowel before it): fatḥah with the article; ḍammah where the
 * third letter has a lasting ḍammah; else kasrah, as in the names (ٱسۡم، ٱبۡن، ٱمۡرُؤ) and the verbs whose ḍammah is not
 * their own (ٱمۡشُواْ، ٱقۡضُواْ، ٱبۡنُواْ، ٱئۡتُواْ).
 */
export function opening(text: string): number {
  const ls = letters(text), [, a, b] = ls;
  if (!a) return KASRA;
  const rest = String.fromCodePoint(...ls.slice(1).map((l) => l.c));
  if (a.c === LAM && !/^لت[قم]/u.test(rest)) return FATHA;
  const third = a.m.has(SHADDA) ? a : b;
  return third?.m.has(DAMMA) && !/^(?:مش|قض|بن|مض|مر|[ئيىءؤ]ت)/u.test(rest) ? DAMMA : KASRA;
}

/** A letter as it is written: each part with the source's code points it stands for. */
interface Written {
  c: number;
  src: number[];
  /** Over (or under) its seat. */
  hamzah?: { low: boolean; src: number[] };
  shadda?: number[];
  /** The vowel or tanwīn. */
  vowel?: [number, number[]];
  sukun?: number[];
  dagger?: number[];
  madda?: number[];
  /** The iqlāb mīm. */
  mim?: number[];
  /** The marks kept as they are: `[code point, place]`, and the last read of its letter's own marks before a small letter. */
  own: [number, number][];
  /** Not read, or a letter of another's length (a wāw or yāʾ under a dagger alif): it has no sukūn. */
  mute: boolean;
  /** An alif that is only written. */
  unread?: boolean;
}

/** The marks the rules below read; every other one is kept. */
const READ = new Set([...VOWELS, ...Object.keys(OPEN).map(Number), SHADDA, K.sukun, K.zero, K.bar, K.line, CGJ, MADDA, DAGGER,
  HAMZA_ABOVE, HAMZA_BELOW, K.mim, K.lowMim, K.waw, K.ya, K.highYa]);
/** Marks that say how a letter with no vowel sign is sounded. */
const SOUNDED = [K.dot, K.imala, K.imalaHafs, HIGH_WAW];

/** The word's letters as they are written. */
function written(ls: readonly Letter[], after: string | null, begun: number | null, zeros: ReadonlySet<number>): Written[] {
  const out: Written[] = [];
  const has = (l: Letter | undefined, ...cs: number[]) => l !== undefined && cs.some((c) => l.m.has(c));
  const vowel = (l: Letter) => [...l.m.keys()].find((c) => VOWELS.has(c) || c in OPEN);
  const last = ls.length - 1;
  for (let k = 0; k <= last; k++) {
    const l = ls[k], next = ls[k + 1], v = vowel(l), prev = out[out.length - 1];
    const at = (...cs: number[]) => cs.flatMap((c) => l.m.get(c) ?? []);
    const own = [...l.m].filter(([c]) => !READ.has(c)) as [number, number][];
    const silent = has(l, K.zero, K.bar);
    // a dagger alif on a wāw, a yāʾ or a kashida: over the letter before, in place of its fatḥah
    if (prev && has(l, DAGGER) && v === undefined && !has(l, SHADDA, HAMZA_ABOVE) && !own.length && prev.dagger === undefined
      && (l.c === WAW || l.c === YA || l.c === MAQSURA || l.c === TATWEEL) && (prev.vowel?.[0] === FATHA || prev.own.some(([c]) => c === K.imala || c === K.imalaHafs))) {
      prev.dagger = [...(prev.vowel?.[1] ?? []), ...at(DAGGER)];
      prev.vowel = undefined;
      if (has(l, MADDA)) prev.madda = at(MADDA);
      if (l.c !== TATWEEL) out.push({ c: l.c, src: [l.i], own: [], mute: true });
      continue;
    }
    // the same on a yāʾ with a small yāʾ of its own vowel after it (يَٰحَسۡرَتَىَٰۧ): the small yāʾ and its vowel stay
    if (prev && l.c === MAQSURA && has(l, DAGGER, K.highYa) && v === FATHA && prev.vowel?.[0] === FATHA && l.m.has(DAGGER) && (l.m.get(K.highYa) ?? Infinity) < l.m.get(FATHA)!) {
      prev.dagger = [...prev.vowel[1], ...at(DAGGER)];
      prev.vowel = undefined;
      out.push({ c: l.c, src: [l.i], own: [[K.highYa, l.m.get(K.highYa)!], [FATHA, l.m.get(FATHA)!]], mute: true });
      continue;
    }
    // the small yāʾ on a kashida after its letter's kasrah: the standing kasrah
    if (prev && l.c === TATWEEL && has(l, K.highYa) && v === undefined && prev.vowel?.[0] === KASRA) {
      prev.vowel = [STANDING_KASRA, [...prev.vowel[1], ...at(K.highYa)]];
      if (has(l, MADDA)) prev.madda = at(MADDA);
      continue;
    }
    // hamzah, fatḥah and alif: an alif with the dagger alif
    if ((l.c === HAMZA || (l.c === TATWEEL && has(l, HAMZA_ABOVE))) && v === FATHA && !own.length && !has(l, SHADDA, DAGGER, K.mim, K.highYa)
      && next?.c === ALIF && [...next.m.keys()].every((c) => c === K.line)) {
      if (k + 1 === last && onWasl(after)) out.push({ c: ALIF, src: [l.i, ...at(HAMZA_ABOVE), next.i], vowel: [FATHA, at(FATHA)], own: [], mute: true });
      else out.push({ c: ALIF, src: [l.i, ...at(HAMZA_ABOVE), next.i], dagger: [...at(FATHA), next.i], own: [], mute: true });
      k++;
      continue;
    }
    // the hamzah of a question before the article, read with a long alif: its dagger alif and maddah stand on the hamzah
    if (l.c === HAMZA && v === FATHA && next?.c === ALIF && next.m.size === 1 && has(next, MADDA) && ls[k + 2]?.c === LAM && has(ls[k + 3], SHADDA)) {
      out.push({ c: HAMZA, src: [l.i], dagger: at(FATHA), madda: [next.m.get(MADDA)!], own: [], mute: true }, { c: ALIF, src: [next.i], own: [], mute: true });
      k++;
      continue;
    }
    // a hamzah on a kashida with fatḥatān and its alif: the alif alone carries it, but after a yāʾ
    if (l.c === TATWEEL && has(l, HAMZA_ABOVE) && v !== undefined && (OPEN[v] ?? v) === FATHATAN && next?.c === ALIF && prev?.c !== YA) {
      out.push({ c: ALIF, src: [l.i, ...at(HAMZA_ABOVE), next.i], vowel: [FATHATAN, at(v)], own: [], mute: true });
      k++;
      continue;
    }
    // (أٓ is the same, written with a maddah)
    if (l.c === ALIF_HIGH && has(l, MADDA) && v === undefined) {
      out.push({ c: ALIF, src: [l.i], dagger: at(MADDA), own, mute: true });
      continue;
    }
    // hamzah with kasrah on an alif, then a yāʾ that is not read: the hamzah stands under the yāʾ
    if (l.c === ALIF_LOW && next?.c === YA && has(next, K.zero) && k + 1 < last) {
      out.push({ c: ALIF, src: [l.i], own: [[SMALL_ZERO, l.i]], mute: true }, { c: MAQSURA, src: [next.i], hamzah: { low: true, src: [l.i] }, vowel: [v ?? KASRA, at(v ?? KASRA)], own, mute: false });
      k++;
      continue;
    }
    // (at the word's end the hamzah stays under its alif, and the yāʾ has the small zero)
    if (l.c === ALIF_LOW && next?.c === YA && has(next, K.zero)) {
      out.push({ c: ALIF, src: [l.i], hamzah: { low: true, src: [l.i] }, ...(v === undefined ? { sukun: [l.i] } : { vowel: [v, at(v)] as [number, number[]] }), own, mute: false },
        { c: YA, src: [next.i], own: [[SMALL_ZERO, next.m.get(K.zero)!]], mute: true });
      k++;
      continue;
    }
    // a kashida with a kasrah and the small yāʾ, then a yāʾ: one yāʾ with both, and the other's vowel
    if (l.c === TATWEEL && has(l, K.highYa) && v === KASRA && next?.c === YA) {
      const nv = vowel(next);
      out.push({ c: YA, src: [l.i, next.i], own: [[K.ya, l.m.get(K.highYa)!], ...(nv ? [[nv, next.m.get(nv)!] as [number, number]] : [])],
        vowel: [KASRA, at(KASRA)], ...(has(l, SHADDA) ? { shadda: at(SHADDA) } : {}), mute: false });
      k++;
      continue;
    }

    const w: Written = { c: l.c, src: [l.i], own, mute: silent };
    out.push(w);
    if (l.c === ALIF && k === last && has(l, K.zero) && prev?.vowel?.[0] === FATHA) { own.push([SMALL_ZERO, l.m.get(K.zero)!]); w.unread = true; }
    // an alif read at a stop alone: joined, it has the small zero (but in أَنَا۠, which every reader knows)
    if (l.c === ALIF && k === last && has(l, K.bar) && after !== null && !/^[وف]?[أا]نا$/u.test(String.fromCodePoint(...ls.map((x) => x.c)))) { own.push([SMALL_ZERO, l.m.get(K.bar)!]); w.unread = true; }
    if (v !== undefined) w.vowel = [OPEN[v] ?? v, at(v)];
    if (has(l, SHADDA)) w.shadda = at(SHADDA);
    if (has(l, K.sukun)) w.sukun = at(K.sukun);
    if (has(l, DAGGER)) {
      w.dagger = at(DAGGER);
      if (v === FATHA) { w.dagger.unshift(...at(FATHA)); w.vowel = undefined; }
    }
    if (has(l, MADDA)) w.madda = at(MADDA);
    if (l.c === WASL || ON_ALIF.has(l.c)) { w.c = ALIF; w.mute = l.c === WASL; }
    if (l.c === ON_WAW) { w.c = WAW; w.hamzah = { low: false, src: [l.i] }; }
    if (l.c === ON_YA) { w.c = YA; w.hamzah = { low: false, src: [l.i] }; }
    // a last yāʾ the engine writes as the rasm of an alif, read as a yāʾ (نَّقۡضِىَ، تُرِى)
    if (l.c === MAQSURA && (v !== undefined || has(l, K.sukun) || prev?.vowel?.[0] === KASRA)) w.c = YA;
    if (has(l, HAMZA_ABOVE, HAMZA_BELOW)) w.hamzah = { low: false, src: at(HAMZA_ABOVE, HAMZA_BELOW) };
    if (begun !== null && k === 0) {
      w.vowel = [begun, [l.i]];
      // (a hamzah of the word's own, changed after it and not written: ٱۦتُونِي)
      if (has(l, K.ya, DAGGER)) { out[0] = { c: ALIF, src: [l.i], vowel: [STANDING_KASRA, at(K.ya, DAGGER)], own, mute: true }; continue; }
    }
    // after hamzat al-waṣl begun on, a sākin hamzah is the letter of its vowel (wafi 77, 103), however it is read joined
    if (begun !== null && k === 1 && v === undefined && (has(l, K.sukun) ? w.hamzah !== undefined || l.c === HAMZA : own.some(([c]) => c === HIGH_WAW || c === K.highYa) || has(l, K.highYa))) {
      // (one with no letter of its own in the rasm lengthens the alif's vowel: ٱءۡتُونِي)
      if (l.c === HAMZA || l.c === TATWEEL) { out.pop(); out[0].vowel = [begun === DAMMA ? INVERTED_DAMMA : STANDING_KASRA, [...out[0].vowel![1], l.i, ...at(K.sukun)]]; continue; }
      w.c = begun === DAMMA ? WAW : YA;
      w.hamzah = undefined;
      w.own = [];
      continue;
    }
    if (w.hamzah && (w.c === YA || w.c === TATWEEL) && k < last && (w.vowel?.[0] === KASRA || w.vowel?.[0] === KASRATAN) && !(l.c === TATWEEL && prev?.madda)) { if (w.c === YA) w.c = MAQSURA; w.hamzah.low = true; }
    // the ṣilah of a hāʾ or a mīm
    if (v === DAMMA && has(l, K.waw) && l.m.get(K.waw)! > l.m.get(DAMMA)!) w.vowel = [INVERTED_DAMMA, at(DAMMA, K.waw)];
    else if (has(l, K.waw)) own.push([K.waw, l.m.get(K.waw)!]);   // (a wāw read where the rasm has an alif: before its vowel)
    const smallYa = has(l, K.ya) ? K.ya : has(l, K.highYa) ? K.highYa : 0;
    if (smallYa && v === KASRA && !has(l, K.sukun) && lone(l, smallYa)) w.vowel = [STANDING_KASRA, at(KASRA, smallYa)];
    else if (smallYa) {
      // (a small yāʾ with a vowel of its own: after the letter's, and its own after it)
      const [a, b] = vowelsAround(l, smallYa);
      w.vowel = a === undefined ? undefined : [OPEN[a] ?? a, at(a)];
      own.push([smallYa, l.m.get(smallYa)!], ...(b === undefined ? [] : [[b, l.m.get(b)!] as [number, number]]));
    }
    // a letter that is written and not read, which is no letter of madd: the small zero
    if (silent && l.c !== ALIF && l.c !== WAW && l.c !== YA && l.c !== MAQSURA) own.push([SMALL_ZERO, at(K.zero, K.bar)[0]]);
    // one that Ḥafṣ reads and this rāwī does not: the small zero too, or nothing would say so
    else if (has(l, K.zero) && zeros.has(l.m.get(K.zero)!) && !own.some(([c]) => c === SMALL_ZERO)) { own.push([SMALL_ZERO, l.m.get(K.zero)!]); if (l.c === ALIF) w.unread = true; }
    // iqlāb: the vowel and a small mīm are the whole tanwīn, with the mīm where it is read
    if (has(l, K.mim, K.lowMim)) {
      if (v === undefined) w.sukun ??= [l.i];
      else w.vowel = [TANWIN_OF[v] ?? v, at(v)];
      if (k < last - 1 || (k === last - 1 && next.c !== ALIF) || after !== null) w.mim = at(K.mim, K.lowMim);
    }
  }
  return out;
}
/** Whether the small yāʾ has no vowel of its own after it. */
const lone = (l: Letter, ya: number) => vowelsAround(l, ya)[1] === undefined;
function vowelsAround(l: Letter, ya: number): [number | undefined, number | undefined] {
  const at = l.m.get(ya)!, vs = [...l.m].filter(([c]) => VOWELS.has(c) || c in OPEN);
  return [vs.find(([, i]) => i < at)?.[0], vs.find(([, i]) => i > at)?.[0]];
}

/** The word written in the IndoPak way. */
export function respell(text: string, around: Around = { before: null, after: null, begins: true, stops: true }): Respelt {
  const signs: [number, number][] = [];
  const ls = letters(text, signs), cps: number[] = [], src: number[][] = [];
  const put = (c: number, from: readonly number[]) => { cps.push(c); src.push([...from]); };
  /** The signs taken out (`AFTER_WORD`) that stood before the source's code point `i`. */
  const putSigns = (i: number) => { while (signs.length && signs[0][1] < i) { const [c, at] = signs.shift()!; put(c, [at]); } };
  const done = (): Respelt => { putSigns(Infinity); return { text: String.fromCodePoint(...cps), src }; };

  const before = around.begins ? null : around.before, after = around.stops ? null : around.after;

  // the opening letters of a sūrah: no letter has a sign of its own but the maddah
  const plain = new Set([MADDA, SHADDA, K.sin, K.imala, K.imalaHafs, K.dot]);
  if (ls.length && ls.every((l) => l.c !== HAMZA && l.c !== WASL && l.c !== TATWEEL && [...l.m.keys()].every((c) => plain.has(c)))) {
    ls.forEach((l, k) => {
      putSigns(l.i);
      put(l.c, [l.i]);
      if (l.c === MIM && !around.apart && (ls[k - 1]?.c === LAM || ls[k - 1]?.c === SEEN) && !ls[k - 1].m.has(K.sin)) put(SHADDA, [l.i]);   // (the name before ends in a mīm, or in a nūn merged into it)
      const own = [...l.m].filter(([c]) => c !== SHADDA || k || before !== null), low = (c: number) => c === SHADDA || c === K.imala || c === K.imalaHafs;
      for (const [c, i] of own) if (low(c)) put(c, [i]);
      if (TWO_LETTER_NAMES.has(l.c) && !l.m.has(MADDA)) put(DAGGER, [l.i]);
      for (const [c, i] of own) if (!low(c)) {
        if (c === K.sin) put(CGJ, []);   // (over the dagger alif: a shaper would put it before)
        put(c === MADDA && !around.lengths ? LONG_MADDA : c, [i]);
      }
    });
    return done();
  }

  const ws = written(ls, after, ls[0]?.c === WASL && before === null ? opening(text) : null, new Set(around.zeros));
  const last = ws.length - 1, stop = after === null, wasl = onWasl(after);
  const sakin = (w: Written) => w.vowel === undefined && w.dagger === undefined && w.shadda === undefined;
  /** Nothing of the word is read after this letter: only an alif that is not read may follow it, or the wāw or yāʾ of its dagger alif. */
  const onlyWritten = (w: Written) => !w.vowel && !w.dagger && !w.madda && !w.shadda && (w.unread || !w.own.length);
  const final = (k: number) => {
    let j = k + 1;
    if (ws[k].dagger && ws[j]?.mute && ws[j].c !== ALIF && onlyWritten(ws[j])) j++;
    if (ws[j]?.c === ALIF && onlyWritten(ws[j])) j++;
    return j > last;
  };

  // the lām of the divine name
  ws.forEach((w, k) => {
    if (w.c === LAM && w.shadda && w.vowel?.[0] === FATHA && ws[k - 1]?.c === LAM && ws[k + 1]?.c === HA && !ws[k + 1].sukun
      && (k + 1 === last || (k + 2 === last && ws[last].c === MIM && ws[last].shadda))) {
      w.dagger = w.vowel[1];
      w.vowel = undefined;
    }
  });
  const first = ws[0], tanwinBefore = before !== null && PLAIN_TANWIN_END.test(before) && onWasl(text);
  if (first && (first.c === WAW || first.c === YA) && !first.shadda && (first.vowel || first.dagger) && before !== null && HELD.test(before)) first.shadda = first.src;
  // (the shaddah of a letter merged into this word goes with the joining)
  if (first?.shadda && before === null) first.shadda = undefined;
  // the plural mīm that has a vowel only before hamzat al-waṣl
  if (stop && onWasl(around.after) && /[هكت][\u064e-\u0650]م[\u064f\u0650]$/u.test(text)) { ws[last].sukun = ws[last].vowel![1]; ws[last].vowel = undefined; }
  // a last yāʾ read as an alif, which the engine leaves without its dagger alif before hamzat al-waṣl: it is read at a stop
  const over = ws[last - 1];
  if (stop && ws[last]?.c === MAQSURA && sakin(ws[last]) && !ws[last].mute && (over?.vowel?.[0] === FATHA || (!over?.vowel && !over?.dagger && over?.own.some(([c]) => c === K.imala)))) {
    over.dagger = over.vowel?.[1] ?? ws[last].src;
    over.vowel = undefined;
    ws[last].mute = true;
  }

  ws.forEach((w, k) => {
    const next = ws[k + 1], prev = ws[k - 1];
    const long = (w.c === WAW && (prev?.vowel?.[0] === DAMMA)) || ((w.c === YA || w.c === MAQSURA) && prev?.vowel?.[0] === KASRA);
    // a letter with no sign: of madd, or merged into the next; not the article's lām, nor an alif
    if (!w.sukun && sakin(w) && !w.mute && w.c !== ALIF && w.c !== MAQSURA && w.c !== HAMZA && !w.own.some(([c]) => SOUNDED.includes(c)) && !(w.c === TATWEEL && !w.hamzah && !w.own.some(([c]) => c === K.nun))
      && !(w.c === LAM && next?.shadda) && !(long && final(k) && !stop && wasl)) w.sukun = w.src;
    else if (w.c === MAQSURA && long && sakin(w) && !w.mute && !w.sukun && !(final(k) && !stop && wasl)) w.sukun = w.src;
    if (prev?.c === TAA && w.c === TA && !w.shadda && ls.some((l) => l.i === prev.src[0] && !l.m.size)) w.shadda = w.src;
  });

  /** An iqlāb mīm that stands after its word's last alif. */
  let late: number[] | null = null;
  ws.forEach((w, k) => {
    putSigns(w.src[0]);
    put(w.c, w.src);
    if (w.hamzah?.low) put(HAMZA_BELOW, w.hamzah.src);
    else if (w.hamzah) { put(CGJ, []); put(HAMZA_ABOVE, w.hamzah.src); put(CGJ, []); }
    const midMim = w.mim && !w.vowel && k < last;
    if (midMim) { put(K.mim, w.mim!); put(CGJ, []); }
    if (k === 0 && tanwinBefore) {
      if (around.damm) { put(K.nun, w.src); put(DAMMA, w.src); } else put(NUN_KASRA, w.src);
    }
    // a small sīn over its letter first; a small letter in the place it is read in; the other signs before the dagger alif, the
    // order a shaper sorts marks in (as it draws them, shape.ts INDOPAK), so each keeps its place in the text
    const putAll = (xs: [number, number][]) => { for (const [c, i] of xs) put(c, [i]); };
    const early = w.own.filter(([c]) => c === K.sin || c === K.nun || (c === K.waw && w.vowel)), late1 = w.own.filter(([c]) => VOWELS.has(c) || c === SMALL_ZERO);
    putAll(early);
    if (w.shadda) put(SHADDA, w.shadda);
    if (w.vowel) {
      const v = w.vowel[0], joined = final(k) && !stop && wasl && v in VOWEL_OF && PLAIN_TANWIN_END.test(text);
      put(joined ? VOWEL_OF[v] : v, w.vowel[1]);
    }
    putAll(w.own.filter((x) => !early.includes(x) && !late1.includes(x)));
    if (w.sukun) put(SUKUN, w.sukun);
    if (w.dagger) put(DAGGER, w.dagger);
    putAll(late1);
    if (w.madda) {
      // the word after gives the maddah its length: a word that ends with it has nothing to lengthen it before a stop
      const ends = final(k) && !(stop && around.madd), own = !ends && !(CALL.test(String.fromCodePoint(...ws.slice(0, k + 1).map((x) => x.c))) && w.dagger);
      if (own && !around.lengths) put(LONG_MADDA, w.madda);
      else if (!ends || !stop) { if (w.c === ALIF) put(CGJ, []); put(MADDA, w.madda); }
    }
    if (w.mim && !midMim) {
      const alif = next(k)?.c === ALIF && k + 1 === last;
      if (!alif) put(w.vowel?.[0] === KASRATAN ? K.lowMim : K.mim, w.mim);
      else late = w.mim;
    }
    if (late && k === last) { put(K.mim, late); late = null; }
  });
  return done();
  function next(k: number): Written | undefined { return ws[k + 1]; }
}
/** The yāʾ of the call and the hāʾ that draws attention (يَٰٓأَيُّهَا، هَٰٓؤُلَآءِ): words of their own, though joined in writing. */
const CALL = /^[وفا]?[يه]$/u;

type Word = Extract<Item, { t: "word" }>;
type Range = [number, number];

/** [start, end) ranges of the source text as ranges of the respelt one: every code point that stands for one in them. A
 *  letter that is not written any more gives its place to the one before it. */
export function moved(ranges: readonly (readonly [number, number])[], src: readonly (readonly number[])[]): Range[] {
  const all = src.map(() => false);
  for (const [a, b] of ranges) {
    let hit = src.map((s) => s.some((i) => i >= a && i < b));
    if (!hit.includes(true)) {
      const near = Math.max(...src.flat().filter((i) => i < a), Math.min(...src.flat()));
      hit = src.map((s) => s.includes(near));
    }
    // (a joiner that stands for nothing goes with what it is between)
    src.forEach((s, j) => { if (!s.length && hit[j - 1] && hit[j + 1]) hit[j] = true; });
    hit.forEach((h, j) => { if (h) all[j] = true; });
  }
  const out: Range[] = [];
  all.forEach((h, j) => {
    if (h && all[j - 1]) out[out.length - 1][1] = j + 1;
    else if (h) out.push([j, j + 1]);
  });
  return out;
}

/**
 * The round zeros of a word's text, by their place in it, on a letter that this rāwī does not read and Ḥafṣ does: one among the
 * letters that differ from Ḥafṣ's (`diff`, a rule's letters), where Ḥafṣ's word has no such zero on that letter, counted from the
 * word's start or from its end. The Indo-Pak muṣḥafs are Ḥafṣ's and have no sign for it; the Madinah script writes every such zero.
 */
export function unreadOwn(it: Word): number[] {
  if (it.text == null || it.hafs == null || !it.text.includes("\u0652")) return [];
  const ranges = [...(it.diff ?? []), ...(it.marks ?? []).flatMap((m) => m.cp)];
  const mine = letters(it.text), his = letters(it.hafs), zero = (l: Letter | undefined, c: number) => l?.c === c && (l.m.has(K.zero) || l.m.has(K.bar));
  return mine.flatMap((l, k) => {
    const at = l.m.get(K.zero);
    if (at === undefined || !ranges.some(([a, b]) => at >= a && at < b)) return [];
    return zero(his[k], l.c) || zero(his[his.length - (mine.length - k)], l.c) ? [] : [at];
  });
}

/** The word with its text and everything that points into it respelt. */
export function respellWord(it: Word, around0: Around): Word {
  const drawn = it.text ?? it.hafs;
  if (drawn == null) return it;
  const around = { ...around0, zeros: unreadOwn(it) };
  const { text, src } = respell(drawn, around);
  // the place of an index: after every code point that stands for what is before it
  const at = (i: number) => src.reduce((n, s, j) => (s.length && Math.max(...s) < i ? j + 1 : n), 0);
  const out: Word = { ...it };
  if (it.pause) out.pause = { ...it.pause, at: at(it.pause.at) };
  if (it.sajdah !== undefined) out.sajdah = at(it.sajdah);
  if (it.text == null) return { ...out, hafs: text };
  out.text = text;
  if (it.hafs != null) out.hafs = it.hafs === it.text ? text : respell(it.hafs, around0).text;
  if (it.marks) out.marks = it.marks.map((m): Mark => ({ ...m, cp: moved(m.cp, src) }));
  for (const k of ["diff", "dot", "taqlil", "maddB"] as const) if (it[k]) out[k] = moved(it[k]!, src);
  // a square is under a letter: each range apart, and of it the part that begins with its letter (a tanwīn's small mīm may stand
  // away from it, خَبِيْرًاۢ)
  const cps = Array.from(text, (c) => c.codePointAt(0)!);
  for (const k of ["thick", "thin"] as const) if (it[k]) out[k] = it[k]!.flatMap((r) => moved([r], src).filter(([a]) => !isMark(cps[a])).slice(0, 1));
  return out;
}

/** The pause signs the reader goes on past, or had better: لا, صلى / صلے, ز, ص. */
const GO_ON = /[\u06d9\u06d6\u0617\u08d5]/u;
/** Whether a reader stops at these signs, or may as well stop as go on (docs/render.md): then the word after is written as
 *  begun on. The last of them says, the pair of three dots (and the sajdah sign) apart; none: he goes on. */
export function stopsAt(pause: { mark: string } | null | undefined): boolean {
  const last = Array.from(pause?.mark ?? "").filter((c) => c !== "\u06db" && c !== "\u06e9").pop();
  return last !== undefined && !GO_ON.test(last);
}
/** Whether an āyah's end is read on past: where the Indo-Pak set has one of the same signs over its circle, as that print
 *  writes the words there. */
const readOn = (pause: { mark: string } | undefined): boolean => pause !== undefined && !stopsAt(pause);
const SIGNS = /[\u06d6-\u06db\u06e9]/gu;

/** A font as a page view names it (engine/src/page.rs `font`). */
function fontBlock(f: FontConfig): PageView["font"] {
  const u = (c: number) => `U+${c.toString(16).toUpperCase().padStart(4, "0")}`;
  return { file: f.file, sha256: f.sha256!, map: Object.fromEntries(Object.entries(f.map).map(([a, b]) => [u(+a), u(b)])) };
}

/** What the page's words depend on that is not in its view. */
export interface Beside {
  /** The words of the same āyah just before the page and just after it (a pack's `before` and `after`, docs/packs.md). */
  before?: string;
  after?: string;
  /** The pause signs after `before`, where the page's are not its own (src/pausesigns.ts `signsBefore`; null: none). */
  beforeSigns?: { mark: string } | null;
  /** The words with a stop drawn on them, each with its text as it is read joined: such a word is drawn as stopped on, the
   *  next as begun on. */
  stops?: ReadonlyMap<string, string | undefined>;
  /** A stop is drawn on the word before the page. */
  begun?: boolean;
  /** The view's maddahs say the length read (src/madd_reader.ts, state "on"). */
  lengths?: boolean;
}

/**
 * The page in the IndoPak script. A word is joined to the next where no āyah ends between them and no sign to stop stands
 * there (`stopsAt`), or over an āyah's end that is read on past (`readOn`; at the page's edge it is a stop), or where the reader merges the one into the other all the same (idghām kabīr over an āyah's end).
 */
export function indopakView<V extends PageView>(view: V, page: Beside = {}): V {
  const words: { it: Word; surah: string }[] = [], endsAfter = new Map<Word, boolean>();   // → read on past
  for (const l of view.lines) if (l.type === "text") for (const it of l.items) {
    if (it.t === "word" && (it.text ?? it.hafs) != null) words.push({ it, surah: it.slot.split(":")[0] });
    else if (it.t === "ayah" && words.length) endsAfter.set(words[words.length - 1].it, readOn(it.pause));
    // (al-Fātiḥah's basmalah stands apart like every sūrah's, where it is no āyah of the rāwī's count too)
    if (it.t === "word" && it.slot === "1:1:4") endsAfter.set(it, false);
  }
  const rules = new Map(view.rules.map((r) => [r.id, r])), bySlot = new Map<string, string[]>();
  for (const r of view.rules) bySlot.set(r.slot, [...(bySlot.get(r.slot) ?? []), `${r.cat}:${r.wajh}`]);
  const says = (slot: string, value: string) => bySlot.get(slot)?.includes(value) ?? false;
  const text = (w: Word) => (w.text ?? w.hafs)!;
  const merged = (w: Word) => w.marks?.some((m) => rules.get(m.rule)?.cat === "idgham_kabir" && m.cp.some(([a]) => a === 0)) ?? false;
  const joined = words.map(({ it, surah }, k) => {
    const n = words[k + 1];
    return !!n && n.surah === surah && !page.stops?.has(it.slot) && ((endsAfter.get(it) ?? !stopsAt(it.pause)) || merged(n.it));
  });
  const firstBegins = page.begun || page.before === undefined || stopsAt(page.beforeSigns === undefined ? { mark: page.before.match(SIGNS)?.join("") ?? "" } : page.beforeSigns);
  const done = new Map<Word, Word>();
  words.forEach(({ it, surah }, k) => {
    const p = words[k - 1], n = words[k + 1];
    const edge = { before: k === 0 ? page.before : undefined, after: k === words.length - 1 ? page.after : undefined };
    const before = p ? (p.surah === surah ? text(p.it) : null) : edge.before?.replace(SIGNS, "") ?? null;
    const after = n ? (n.surah === surah ? text(n.it) : null) : edge.after?.replace(SIGNS, "") ?? null;
    done.set(it, respellWord(it, {
      before, after,
      begins: p ? !joined[k - 1] : firstBegins,
      stops: n ? !joined[k] : edge.after === undefined || page.stops?.has(it.slot) || stopsAt(it.pause),
      damm: p !== undefined && says(p.it.slot, "iltiqa_sakinayn_tanwin:damm"),
      apart: says(it.slot, "idgham_saghir_word:izhar"),
      lengths: page.lengths,
      madd: ownHamzah(page.stops?.get(it.slot)),
    }));
  });
  return { ...view, font: fontBlock(INDOPAK), lines: view.lines.map((l): ViewLine => l.type === "text" ? { ...l, items: l.items.map((it) => (it.t === "word" ? done.get(it) ?? it : it)) }
    : l.text !== undefined ? { ...l, text: respellPhrase(l.text) } : l) };
}

/** Words written with spaces between them and read joined (the basmalah). */
export function respellPhrase(text: string): string {
  const ws = text.split(" ");
  return ws.map((w, k) => respell(w, { before: ws[k - 1] ?? null, after: ws[k + 1] ?? null, begins: k === 0, stops: k === ws.length - 1 }).text).join(" ");
}
