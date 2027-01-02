/**
 * What the IndoPak script must keep and must have, on every word of a page view (test/corpus_units.ts, unit `indopak`): the
 * rāwī's own letters, no sign of the engine's that the script has another for, no letter with signs the Indo-Pak text never
 * writes together, every sign the font lacks drawn as itself, no drawn-in sign that meets another mark, and no dagger alif on
 * its letter's shaddah; a maddah on every letter read with ṭūl; the iqlāb's kasrah and low mīm under a last jīm or ḥāʾ (`bowlFault`, broken in bowl_iqlab.test.ts);
 * and a word written with its pause sign in it is the page's word (`signFault`).
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { drawnItem, drawnText, lineRuns, outlinePolys, type Item, type PageView, type Piece } from "../src/layout.ts";
import { respell, respellWord, unreadOwn, type Around } from "../src/indopak.ts";
import { INDOPAK, type Shaper } from "../src/shape.ts";
import { linesOf, TEXT } from "../scripts/indopak_text.ts";
import { loadIndopak } from "../scripts/node.ts";
import { touches } from "./form_checks.ts";
import { sections, SectionsFailed } from "./sections.ts";
import { textLines } from "./view_checks.ts";

type Word = Extract<Item, { t: "word" }>;

export interface ScriptCtx {
  shaper: Shaper;
  /** The letters with their signs that the Indo-Pak text writes (`clusters`). */
  known: ReadonlySet<string>;
  /** Words already looked at (a word is on many pages). */
  seen: Set<string>;
  /** What was asked of a word and was right, by the section and all that its answer is read from (`right`). */
  passed?: Set<string>;
  /** Those of the page in hand that were not. */
  fresh: Word[];
}
export const scriptCtx = async (shaper?: Shaper): Promise<ScriptCtx> =>
  ({ shaper: shaper ?? await loadIndopak(), known: new Set(linesOf(readFileSync(TEXT, "utf8")).flatMap(clusters)), seen: new Set(), fresh: [] });

const PAUSE = /[\u06d6-\u06db\u0614\u0615\u0617\u08d5-\u08d7\u08db\u08dd-\u08df\u08e2\u06dd\u06de\u06e9\u034f]/gu;
const MARK = /[\u064b-\u065f\u0670\u06dc-\u06ed\u08d3-\u08ff\u089c]/u;
/** The signs of the other readings, which the Indo-Pak muṣḥafs have none for: the script keeps the engine's. */
const OF_OTHERS = /[\u065c\u06ea\u06ec\u06e5\u06e6\u06e7\u06e8\u08f3\u06dc\u06e3]/u;

/** Letters with signs that no word of the Indo-Pak text has and another rāwī's needs, each of signs that text writes: the standing
 *  kasrah of a yāʾ that is read and not written, on a hamzah (دعاءِ, Nāfiʿ's النبيئين, Hishām's أفئيدة) or a letter with shaddah (تسألنّ); the
 *  inverted ḍammah on one with shaddah (al-Sūsī's الرّيا, Qunbul's يوجهه); a letter that is not read when joined (the hāʾ of
 *  يتسنه); a wāw's hamzah with kasrah (اللؤلؤ, whose hamzah the text writes after the wāw). */
const OTHER_WORDS = new Set(["ـ\u0654\u0656", "ـ\u0655\u0656", "ء\u0656", "ب\u0651\u0656", "ب\u0651\u0657", "ب\u06df", "و\u0654\u0650", "و\u0654\u064d"]);

/** A word that ends in a jīm, ḥāʾ or khāʾ with the iqlāb's low mīm (and its kasrah: kasratan in the IndoPak script). */
export const BOWL_END = /[\u062c-\u062e][\u064b-\u065f]*\u06ed[\u06d6-\u06dc]*$/u;
/** What is wrong with the kasrah and low mīm of such a word as its pieces stand, or null: both are under the letter's ink and
 *  within it across, the mīm no higher than the kasrah, and nothing in the word meets anything (src/layout/marks.ts `BOWL_IQLAB`). */
export function bowlFault(shaper: Shaper, text: string, ps: readonly Piece[]): string | null {
  const cps = Array.from(text), mim = ps.find((p) => cps[p.ch] === "\u06ed");
  const kasrah = mim && ps.find((p) => p.letter === mim.letter && (cps[p.ch] === "\u0650" || cps[p.ch] === "\u064d"));
  const base = mim && ps.find((p) => p.letter === mim.letter && !p.over);
  if (!mim || !kasrah || !base) return "no letter, kasrah and low mīm to look at";
  const box = (p: Piece) => { const [a, b, c, d] = shaper.inkBounds(p.g); return [p.x + a * p.scale, p.y + b * p.scale, p.x + c * p.scale, p.y + d * p.scale]; };
  const [left, foot, right] = box(base);
  for (const [name, m] of [["kasrah", kasrah], ["low mīm", mim]] as const) {
    const [a, , c, top] = box(m);
    if (!(top < foot)) return `the ${name} is not under the letter`;
    if (!(a > left && c < right)) return `the ${name} reaches past the letter`;
  }
  if (!(box(mim)[3] <= box(kasrah)[3])) return "the low mīm stands higher than the kasrah";
  const met = touches(shaper, text, ps);
  return met.length ? `ink meets: ${met.join(", ")}` : null;
}

/** A text's letters, each with its signs; the letters that carry a length or a hamzah by name, any other as one. (The text writes a
 *  last yāʾ with one code point or the other, which the font draws alike, and an iqlāb's small mīm high or low.) */
export function clusters(text: string): string[] {
  const out: string[] = [];
  for (const c of text.replace(PAUSE, "").replace(/[\s\u202e٠-٩]/gu, "").replaceAll("ى", "ي").replaceAll("\u06ed", "\u06e2")) {
    if (!MARK.test(c)) out.push(/[اويـء]/u.test(c) ? c : "ب");
    else if (out.length) out[out.length - 1] += c;
  }
  return out;
}

/** The letters of a word whichever of the two scripts it is in: what stands for a hamzah's seat is the seat, and a hamzah with
 *  its alif is the alif. */
export const rasm = (t: string): string => t.replace(/[أإآٱ]/gu, "ا").replaceAll("ؤ", "و").replace(/[ئى]/gu, "ي")
  .replace(/[^\u0621-\u063a\u0641-\u064a]/gu, "").replace(/ءا/gu, "ا").replaceAll("ء", "");

/** The engine's signs that are written another way: its sukūn, silent bar and open tanwīn, hamzat al-waṣl, a hamzah in one code
 *  point with its seat. */
const ENGINE_ONLY = /[\u06e1\u06e0\u06e4\u065e\u0671\u0622-\u0626]/u;

/** Asks `check` of a word unless the same was asked before, of the same `of`, and was right: a word is on many pages and in every
 *  rāwī's. What was wrong is asked again, so each place that has it is named. */
function right(ctx: ScriptCtx, section: string, of: string, check: () => void): void {
  const key = `${section} ${of}`, passed = (ctx.passed ??= new Set());
  if (passed.has(key)) return;
  check();
  passed.add(key);
}

/** `madds`: the page as drawn with its madd signs (`drawn` is without). */
export function checkScript(ctx: ScriptCtx, engine: PageView, drawn: PageView, madds?: PageView): { words: number; signs: number } {
  const S = sections(), out = { words: 0, signs: 0 };
  const wordsOf = (v: PageView) => textLines(v).flatMap((l) => l.items.filter((i): i is Word => i.t === "word" && (i.text ?? i.hafs) != null));
  const was = wordsOf(engine), now = wordsOf(drawn);
  const at = (it: Word) => `${drawn.rawi} p${drawn.page} ${it.slot} ${it.text ?? it.hafs}`;
  assert.equal(now.length, was.length);
  S.run("rasm", () => now.forEach((it, k) => {
    const text = (it.text ?? it.hafs)!, his = (was[k].text ?? was[k].hafs)!;
    right(ctx, "rasm", JSON.stringify([text, his]), () => assert.equal(rasm(text), rasm(his), `${at(it)}: other letters`));
  }));
  S.run("own_signs", () => now.forEach((it) => assert.doesNotMatch((it.text ?? it.hafs)!, ENGINE_ONLY, `${at(it)}: a sign of the engine's`)));
  S.run("clusters", () => now.forEach((it) => right(ctx, "clusters", (it.text ?? it.hafs)!, () => {
    for (const c of clusters((it.text ?? it.hafs)!)) assert.ok(ctx.known.has(c) || OF_OTHERS.test(c) || OTHER_WORDS.has(c), `${at(it)}: no word of the Indo-Pak text has ${[...c].map((x) => x.codePointAt(0)!.toString(16)).join(" ")} on one letter`);
  })));
  S.run("meets", () => now.forEach((it) => {
    out.words++;
    const text = (it.text ?? it.hafs)!, key = JSON.stringify([text, it.dot, it.taqlil]);
    if (ctx.seen.has(key) || !OF_OTHERS.test(text)) return;
    ctx.seen.add(key);
    out.signs++;
    ctx.fresh.push(it);
    const met = meeting(ctx.shaper, it);
    assert.equal(met, null, `${at(it)}: ${met}`);
  }));
  S.run("bowl", () => now.forEach((it) => {
    const text = (it.text ?? it.hafs)!, key = `bowl ${text}`;
    if (!BOWL_END.test(text) || ctx.seen.has(key)) return;
    ctx.seen.add(key);
    const not = bowlFault(ctx.shaper, text, piecesOf(ctx.shaper, it));
    assert.equal(not, null, `${at(it)}: ${not}`);
  }));
  // (a length's range that lost its maddah in the spelling: 2:125:10, whose small yāʾ is written as the standing kasrah)
  S.run("ṭūl", () => {
    const all = madds ? textLines(madds).flatMap((l) => l.items) : [];
    all.forEach((it, k) => {   // (a word with no word after it ends its āyah, or the page)
      const not = it.t === "word" && it.maddB ? unsigned(it, !!it.pause || all[k + 1]?.t !== "word") : null;
      assert.equal(not, null, `${at(it as Word)}: ${not}`);
    });
  });
  S.run("signs_after", () => was.forEach((it) => {
    if (!signed(it)) return;
    // (all of the word but where it stands)
    right(ctx, "signs_after", JSON.stringify({ ...it, slot: "" }), () => { const not = signFault(it); assert.equal(not, null, `${at(it)}: ${not}`); });
  }));
  S.run("drawn", () => ctx.fresh.splice(0).forEach((it) => { const not = undrawn(ctx.shaper, it); assert.equal(not, null, `${at(it)}: ${not}`); }));
  if (S.fails.length) throw new SectionsFailed(S.fails);
  return out;
}

/** A letter read with ṭūl (`maddB`) that has no maddah in the word as spelt, so no sign is drawn, or null. Not the last letter of a
 *  word (the alif of a plural after it or not) that `ends` a phrase (its pause sign, an āyah's end): the script writes no length
 *  there that only the next word gives. */
export function unsigned(it: Word, ends = false): string | null {
  const cps = Array.from((it.text ?? it.hafs)!), last = (b: number) => /^ا?[\p{Mn}]*$/u.test(cps.slice(b).join("").replace(PAUSE, ""));
  const range = it.maddB?.find(([a, b]) => !cps.slice(a, b).some((c) => c === "\u0653" || c === "\u089c" || c === "\u0622") && !(ends && last(b)));
  return range ? `the letter at ${range[0]} is read with ṭūl and has no maddah` : null;
}

/** What is wrong with a word that carries a pause sign or the sajdah's when its text is written with the sign in it, as the card
 *  and the lists draw a word (`spell` of `drawnText`), or null: it is the page's word, respelt first and given its sign after
 *  (`respellWord`), whether stopped on or joined, with its own hamzah's madd or not. */
export function signFault(it: Word, spell: (text: string, around: Around) => string = (t, a) => respell(t, a).text): string | null {
  if (!signed(it)) return null;
  for (const stops of [true, false]) for (const madd of [true, false]) {
    const around: Around = { before: null, after: stops ? null : "قَالَ", begins: true, stops, madd };
    const alone = spell(drawnText(it)!, { ...around, zeros: unreadOwn(drawnItem(it)) }), page = drawnText(respellWord(it, around))!;
    if (alone !== page) return `with its sign written in it is ${hex(alone)}, and the page's word is ${hex(page)}`;
  }
  return null;
}
const signed = (it: Word) => !!it.pause || it.sajdah !== undefined;
const hex = (t: string) => Array.from(t, (c) => c.codePointAt(0)!.toString(16)).join(" ");

/** The signs drawn in, not the font's: `SIGN_GLYPH` (the tas-hīl diamond, the rings) and past them the stand-ins (src/shape.ts). */
const DRAWN_IN = 0x10000;
/** A word's glyphs as the page places them, alone on a line. */
export const piecesOf = (shaper: Shaper, it: Word) => lineRuns(shaper, { n: 1, type: "text", items: [drawnItem(it, "gap")] } as unknown as Parameters<typeof lineRuns>[1])[0].pieces;
/** A sign the font lacks that is not drawn as itself, or null: it is shaped as a sign the font has (`StandIn`), and would be read as
 *  that one (a tas-hīl dot as a sukūn). */
export function undrawn(shaper: Shaper, it: Word): string | null {
  const ps = piecesOf(shaper, it), cps = Array.from((it.text ?? it.hafs)!, (c) => c.codePointAt(0)!);
  const k = cps.findIndex((c, i) => INDOPAK.standIn![INDOPAK.map[c] ?? c] && !ps.some((p) => p.ch === i && p.g >= DRAWN_IN));
  return k < 0 ? null : `U+${cps[k].toString(16).padStart(4, "0")} (code point ${k}) is not drawn as itself`;
}
/** A sign drawn in (`DRAWN_IN`) that lies on another glyph of its word, or a dagger alif on a shaddah, or null. (The small sīn is
 *  the font's own, placed by the font.) */
export function meeting(shaper: Shaper, it: Word, ps = piecesOf(shaper, it)): string | null {
  const cps = Array.from((it.text ?? it.hafs)!, (c) => c.codePointAt(0)!);
  for (const s of ps) {
    const own = s.g < DRAWN_IN;
    if (own && cps[s.ch] !== 0x0670) continue;
    const b = shaper.inkBounds(s.g), k = s.scale ?? 1, [x0, y0, x1, y1] = [s.x + b[0] * k + 8, s.y + b[1] * k + 8, s.x + b[2] * k - 8, s.y + b[3] * k - 8];
    for (const q of ps) {
      if (q === s || (own && cps[q.ch] !== 0x0651)) continue;
      let n = 0;
      // (points along every edge, not its ends alone: an alif is two long straight ones)
      for (const poly of outlinePolys(shaper.glyphCommands(q.g))) poly.forEach(([ax, ay], i) => {
        const [bx, by] = poly[(i + 1) % poly.length], steps = Math.ceil(Math.hypot(bx - ax, by - ay) / 15) || 1;
        for (let j = 0; j < steps; j++) {
          const x = q.x + (ax + (bx - ax) * j / steps) * (q.scale ?? 1), y = q.y + (ay + (by - ay) * j / steps) * (q.scale ?? 1);
          if (x > x0 && x < x1 && y > y0 && y < y1) n++;
        }
      });
      if (n > 2) return `a sign lies on ${n} points of another glyph (code points ${s.ch} and ${q.ch})`;
    }
  }
  return null;
}
