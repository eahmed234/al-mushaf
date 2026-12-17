/**
 * Line justification for DigitalKhatt's New Madina font (hb-madina.otf): a port of DigitalKhatt's `justifyLine`, as
 * a `FitLine` for layout.ts.
 *
 * Derived from digitalkhatt-js, apps/site-angular/src/app/components/hbmedina/just.service.ts (and the geometry in
 * hbmedina/page_view.ts, mushaf-viewer/base-mushaf-viewer.component.ts), commit
 * be4e771fe0fd664042c11cc48c0b846e0e548a9b, https://github.com/DigitalKhatt/digitalkhatt-js
 *   Copyright (c) 2020–present DigitalKhatt contributors. MIT License: see web/licenses/digitalkhatt-js-MIT.txt.
 * Changes are marked DEVIATION below and listed in build/justify_report.md.
 *
 * The algorithm (`justifyLine`, JustStyle.XScale, MushafLayoutType.NewMadinah):
 * - natural width ≤ target (stretch):
 *   1. spaces stretch first, together, up to a cap: a plain space by min(100, space) units, a space beside an āyah
 *      end by min(200, 2·space);
 *   2. if the line is still short, `applyExperimentalJust` tries OpenType features letter by letter, word by word,
 *      in a fixed order of passes (kashidas on letter pairs: cv01 on the first letter + cv02 on the second, cv10-cv18
 *      to break a ligature first; cv03 on kāf; wider final forms: cv01 on the letter + cv01 on its fatḥah), re-shaping
 *      the word after each step and keeping it only while the line stays strictly under the target; the first step
 *      that would overflow ends the whole stretch;
 *   3. whatever is left goes to every space equally (beyond the cap).
 *   The pass order is applyExperimentalJust's (PASSES); `passOrder: "experimental2"` runs DigitalKhatt's newer order
 *   (PASSES2, a trial option, off by default).
 * - natural width > target (shrink): no feature and no space change; the whole line is scaled horizontally by
 *   target / natural width.
 *
 * DEVIATIONs (options, `JustifyOptions`; DEFAULT_JUSTIFY is the renderer's default, DK_JUSTIFY the port exactly):
 * - shrink: an overfull line first tightens its spaces, evenly, until neighbouring words' ink would come closer than
 *   `spaceFloor` units (default 50, half the natural space); only the rest is a horizontal scale. Optionally the
 *   font's `shr1` feature first (`shrinkFeatures`, off). Why: the font with DigitalKhatt's text width leaves 52% of
 *   Ḥafṣ's lines wider than the line; the font itself provides for a space shrink (`shr2`, `expfactors 0 -0.75` on the
 *   space: to 25 units) that only DigitalKhatt's own engine runs, stock HarfBuzz ignores it (build/justify_options.md).
 * - ṣilah: `silahPad` (default 60) units more on the gap after a word ending in the small wāw / yāʾ (U+06E5/U+06E6),
 *   a spacing glyph with no side bearing, at every width.
 * - pause signs: `pauseGap` (default on): the pause sign is drawn in the gap after its word (layout.ts `PAUSE_SIGN`),
 *   and that gap keeps its floor (`Run.gapMin`) at every width: in a stretch it starts there (as the ṣilah pad does),
 *   in a shrink it is that gap's least width, so it is never the first to shrink. Off (DK_JUSTIFY): the sign is in the
 *   word, as DigitalKhatt's text writes it, and every gap of a line is one width.
 * - stretch: `skipOverflow` (default on): a feature step that would overflow the line is skipped and the passes go
 *   on, instead of ending step 2 there; the spaces take only what no step can fill.
 * - width (geometry, not a `JustifyOptions`): the default text block is DEFAULT_TEXT_WIDTH (16,500 font units), not
 *   DigitalKhatt's MADINA_TEXT_WIDTH (15,437.65): the same page with letters 6.4% smaller. DigitalKhatt's exact fit
 *   (DK_JUSTIFY) is drawn at its own width (`fitWidth`).
 *
 * Text: the rules match on the base letters of each word (marks skipped), split into sub-words at the letters that
 * don't join to the left. Our words come from KFGQPC's encoding, theirs from DigitalKhatt's: see NORM.
 */
import type { FeatureRange } from "./shape.ts";
import { DOT, fitNatural, pieces, sliceGeometry, type Fit, type FitContext, type FitLine, type Geometry, type Run } from "./layout.ts";

// --- geometry ---------------------------------------------------------------------------------

/** DigitalKhatt's page (just.service.ts PAGE_WIDTH, MARGIN, FONTSIZE, INTERLINE: in a 17000-unit page width) and the
 *  New Madinah page width in ems (base-mushaf-viewer: font size = page width / 16.2). */
export const DK_PAGE = { pageWidth: 17000, margin: 400, fontSize: 1000, interline: 1800, pageEm: 16.2 } as const;
/** The text width of every full line, in font units (1000/em): 16.2 em × (17000 − 2·400)/17000 = 15437.65. */
export const MADINA_TEXT_WIDTH = DK_PAGE.fontSize * DK_PAGE.pageEm * (DK_PAGE.pageWidth - 2 * DK_PAGE.margin) / DK_PAGE.pageWidth;

/**
 * DEVIATION (width): the renderer's default text width, font units: 16,500 against DigitalKhatt's 15,437.65
 * (MADINA_TEXT_WIDTH), the same page and line pitch with letters 6.4% smaller. At DigitalKhatt's width this font is too
 * wide for the Madinah line breaks (Ḥafṣ: 46% of the full lines scaled, 77 below 0.8); at 16,500 far fewer are, and
 * more lines stretch their spaces past the cap instead (build/justify_options.md, build/justify_report.md). Decided
 * 2026-12-03 by the project's owner on comparison sheets. DigitalKhatt's exact fit keeps its own width (`fitWidth`).
 */
export const DEFAULT_TEXT_WIDTH = 16500;

/** The text width a fit is drawn at: DigitalKhatt's own for its exact fit (DK_JUSTIFY), else DEFAULT_TEXT_WIDTH. */
export function fitWidth(dk: boolean): number {
  return dk ? MADINA_TEXT_WIDTH : DEFAULT_TEXT_WIDTH;
}

/** render/slice.py's page (20 px margins, lines 2300 units apart) at one font size for the whole muṣḥaf: a full line
 *  is `textWidth` font units wide (default DEFAULT_TEXT_WIDTH; DigitalKhatt's is MADINA_TEXT_WIDTH). A wider
 *  `textWidth` is a smaller font on the same page; the line pitch is DigitalKhatt's page's at every width. */
export function madinaGeometry(pageWidthPx = 1040, upem = 1000, textWidth = DEFAULT_TEXT_WIDTH): Geometry {
  const g = sliceGeometry((pageWidthPx - 40) / textWidth, upem);
  g.width = pageWidthPx;
  // the page keeps its line pitch: only the letters get smaller
  g.lineHeight = sliceGeometry((pageWidthPx - 40) / MADINA_TEXT_WIDTH, upem).lineHeight;
  return g;
}

// --- letters (just.service.ts) ------------------------------------------------------------------

const RIGHT_NO_JOIN = "آاٱأإدذرزوؤءة";
const DUAL_JOIN = "بتثجحخسشصضطظعغفقكلمنهيئى";
const BASES = new Set([...DUAL_JOIN, ...RIGHT_NO_JOIN]);
const HAMZA = "ء";
const FATHA = "َ", SHADDA = "ّ";
const FINAL_ASCENDANT = "آادذٱأإكلهة";

/**
 * DEVIATION (text): DigitalKhatt's text writes every hamza letter decomposed (alef/wāw/yāʾ + CGJ + U+0654/U+0655,
 * qurantext.service.ts adjustText), so its rules never see U+0623-U+0626; KFGQPC's (ours) writes them precomposed.
 * For matching, each is read as the letter DigitalKhatt's text has in its place, so a word gets the rules it gets
 * there. (No U+0622 occurs in our data; alef + U+0653 is already DigitalKhatt's form.)
 */
const NORM: Readonly<Record<string, string>> = {
  "أ": "ا", "إ": "ا", "آ": "ا", "ؤ": "و", "ئ": "ي",
};
/** In DigitalKhatt's text a CGJ follows these letters' base, so the fatḥah after them is never found: kept so. */
const PRECOMPOSED_HAMZA = new Set(Object.keys(NORM));

// --- the line as the rules see it -----------------------------------------------------------------

const SpaceType = { Simple: 1, Aya: 2 } as const;
type SpaceType = (typeof SpaceType)[keyof typeof SpaceType];
const Applied = { NoChange: 0, Positive: 1, Overflow: 2, Forbidden: 3 } as const;
type Applied = (typeof Applied)[keyof typeof Applied];
const Stretch = {
  None: 0, Beh: 1, FinaAscendant: 2, OtherKashidas: 3, Kaf: 4, SecondKashidaNotSameSubWord: 5, SecondKashidaSameSubWord: 6,
} as const;
type Stretch = (typeof Stretch)[keyof typeof Stretch];

interface SubWord { baseText: string; baseIndexes: number[] }
interface WordInfo {
  startIndex: number;
  endIndex: number;
  baseText: string;
  baseIndexes: number[];
  subwords: SubWord[];
}
interface LineTextInfo {
  /** The line's characters (code points, normalised by NORM), words joined by one space. */
  lineText: string[];
  /** The same, as written. */
  orig: string[];
  ayaSpaces: number;
  simpleSpaces: number;
  /** Per gap between runs k and k+1: its type. */
  gapTypes: SpaceType[];
  wordInfos: WordInfo[];
  globalFeatures: FeatureRange[];
}
type Feat = { name: string; value: number };
interface LayoutResult { parWidth: number; appliedKashidas: Map<Stretch, [subWord: number, charInSubWord: number]> }
interface JustInfo {
  fontFeatures: Map<number, Feat[]>;
  desiredWidth: number;
  textLineWidth: number;
  layoutResults: LayoutResult[];
  width: (wordIndex: number, features: Map<number, Feat[]>) => number;
  /** DEVIATION (stretch): a step that would overflow is skipped and the passes go on (JustifyOptions.skipOverflow). */
  skipOverflow: boolean;
  /** Steps skipped because they would overflow (skipOverflow only). */
  skipped: number;
  /** Steps kept, by the kind of the pass that made them. */
  steps: { kashida: number; alternate: number };
  /** The kind of the pass running. */
  kind: "kashida" | "alternate";
  /** skipOverflow only: per word, a count of the steps kept on it (its features change only then). */
  wordVersion: number[];
  /** skipOverflow only: the width increase of each step that overflowed, by step and word version. The same step
   *  on an unchanged word gives the same width, so it is not shaped again while it would still overflow. */
  overflowed: Map<string, number>;
}
interface AppliedFeature { feature: Feat; calcNewValue?: (prev: number | undefined, curr: number) => number }

/** analyzeLineForJust, over our runs. */
function analyze(runs: readonly Run[], globalFeatures: FeatureRange[]): LineTextInfo {
  const lineText: string[] = [], orig: string[] = [];
  const cps = runs.map((r) => Array.from(r.text));
  const total = cps.reduce((a, c) => a + c.length, 0) + Math.max(0, runs.length - 1);
  const info: LineTextInfo = { lineText, orig, ayaSpaces: 0, simpleSpaces: 0, gapTypes: [], wordInfos: [], globalFeatures };
  runs.forEach((run, w) => {
    if (w > 0) {
      // a space after an āyah number's digit or before an āyah end sign is an āyah space
      const prev = lineText[lineText.length - 1].codePointAt(0)!;
      const next = cps[w][0]?.codePointAt(0);
      const aya = (prev >= 0x0660 && prev <= 0x0669) || next === 0x06dd;
      info.gapTypes.push(aya ? SpaceType.Aya : SpaceType.Simple);
      if (aya) info.ayaSpaces++; else info.simpleSpaces++;
      lineText.push(" "); orig.push(" ");
    }
    const start = lineText.length;
    const word: WordInfo = { startIndex: start, endIndex: start - 1, baseText: "", baseIndexes: [], subwords: [{ baseText: "", baseIndexes: [] }] };
    info.wordInfos.push(word);
    // DEVIATION (text): the tas-hīl dot letter (tatweel + U+06EC, shaped between ZWNJs) joins neither neighbour,
    // so a sub-word ends before it and another starts after it.
    const dotEdges = new Set<number>();
    if (run.item.t === "word" && run.item.text != null) for (const [s, e] of run.item.dot ?? []) { dotEdges.add(s); dotEdges.add(e); }
    cps[w].forEach((c, k) => {
      const i = start + k;
      const ch = NORM[c] ?? c;
      lineText.push(ch); orig.push(c);
      if (dotEdges.has(k) && word.subwords[word.subwords.length - 1].baseText) word.subwords.push({ baseText: "", baseIndexes: [] });
      if (BASES.has(ch)) {
        word.baseText += ch;
        word.baseIndexes.push(k);
        let isHamza = false;
        if (ch === HAMZA) {
          word.subwords.push({ baseText: "", baseIndexes: [] });
          isHamza = true;
        }
        const sub = word.subwords[word.subwords.length - 1];
        sub.baseText += ch;
        sub.baseIndexes.push(k);
        if (i < total - 1 && RIGHT_NO_JOIN.includes(ch) && !isHamza) word.subwords.push({ baseText: "", baseIndexes: [] });
      }
      word.endIndex++;
    });
  });
  return info;
}

// --- the passes (just.service.ts, unchanged in substance) ---------------------------------------

/** skipOverflow only: a step known to overflow at the line's present width (see JustInfo.overflowed), or null. */
function knownOverflow(ji: JustInfo, wordIndex: number, step: string): string | null {
  if (!ji.skipOverflow) return null;
  const key = `${step}|${wordIndex}|${ji.wordVersion[wordIndex]}`;
  const d = ji.overflowed.get(key);
  if (d !== undefined && ji.textLineWidth + d >= ji.desiredWidth) {
    ji.skipped++;
    return key;
  }
  return null;
}

function tryApplyFeatures(wordIndex: number, ji: JustInfo, newFeatures: Map<number, Feat[]>, step = ""): Applied {
  const layout = ji.layoutResults[wordIndex];
  const wordNewWidth = ji.width(wordIndex, newFeatures);
  const diff = wordNewWidth - layout.parWidth;
  if (wordNewWidth !== layout.parWidth && ji.textLineWidth + diff < ji.desiredWidth) {
    ji.textLineWidth += diff;
    layout.parWidth = wordNewWidth;
    ji.fontFeatures = newFeatures;
    ji.steps[ji.kind]++;
    if (ji.skipOverflow) ji.wordVersion[wordIndex]++;
    return Applied.Positive;
  } else if (diff === 0) {
    return Applied.NoChange;
  }
  // DEVIATION (stretch): with skipOverflow the step is passed over like a forbidden one, and the passes go on
  if (ji.skipOverflow) {
    ji.skipped++;
    ji.overflowed.set(`${step}|${wordIndex}|${ji.wordVersion[wordIndex]}`, diff);
    return Applied.Forbidden;
  }
  return Applied.Overflow;
}

function mergeFeatures(prev: Feat[] | undefined, add: AppliedFeature[]): Feat[] {
  const merged = prev ? prev.map((x) => ({ ...x })) : [];
  for (const n of add) {
    const exist = merged.find((p) => p.name === n.feature.name);
    if (exist) exist.value = n.calcNewValue ? n.calcNewValue(exist.value, n.feature.value) : n.feature.value;
    else merged.push({ name: n.feature.name, value: n.calcNewValue ? n.calcNewValue(undefined, n.feature.value) : n.feature.value });
  }
  return merged;
}

interface SubWordsMatch { subWordIndexes: number[]; matches: RegExpMatchArray[][] }
/** Per word, its matches by rule set: a word's base letters do not change while its line is justified, and the
 *  passes repeat rule sets (Beh, FinaAscendant, ... several times), so each set is matched once per word. */
const subWordMatches = new WeakMap<WordInfo, Map<RegExp[], SubWordsMatch>>();
function matchSubWords(w: WordInfo, exprs: RegExp[]): SubWordsMatch {
  let byRes = subWordMatches.get(w);
  if (!byRes) subWordMatches.set(w, (byRes = new Map()));
  const hit = byRes.get(exprs);
  if (hit) return hit;
  const result: SubWordsMatch = { subWordIndexes: [], matches: [] };
  byRes.set(exprs, result);
  w.subwords.forEach((sub, subIndex) => {
    const ms: RegExpMatchArray[] = [];
    result.matches.push(ms);
    for (const re of exprs) for (const m of sub.baseText.matchAll(re)) ms.push(m);
    if (ms.length > 0) result.subWordIndexes.push(subIndex);
  });
  return result;
}

const has = (set: string, c: string | undefined) => c !== undefined && c !== "" && set.includes(c);

/** The fatḥah on a letter (directly after it, or after its shaddah), unless DigitalKhatt's text has a CGJ there. */
function fathaAfter(li: LineTextInfo, index: number): number | undefined {
  if (PRECOMPOSED_HAMZA.has(li.orig[index])) return undefined;
  const t = li.lineText;
  if (t[index + 1] === FATHA) return index + 1;
  if (t[index + 1] === SHADDA && t[index + 2] === FATHA) return index + 2;
  return undefined;
}

function applyKashida(li: LineTextInfo, ji: JustInfo, wordIndex: number, subWordIndex: number, firstSub: number, secondSub: number): Applied {
  const step = `k${subWordIndex}.${firstSub}.${secondSub}`;
  if (knownOverflow(ji, wordIndex, step)) return Applied.Forbidden;
  const wordInfo = li.wordInfos[wordIndex];
  const sub = wordInfo.subwords[subWordIndex];
  const firstMatchIndex = sub.baseIndexes[firstSub];
  const secondMatchIndex = sub.baseIndexes[secondSub];
  const firstIndexInLine = wordInfo.startIndex + firstMatchIndex;
  const secondIndexInLine = wordInfo.startIndex + secondMatchIndex;
  const temp = new Map(ji.fontFeatures);
  const firstPrev = temp.get(firstIndexInLine);
  const secondPrev = temp.get(secondIndexInLine);
  const forbidden: Applied = Applied.Forbidden;
  if (secondPrev?.find((a) => a.name === "cv01")) return forbidden;

  const c3 = li.lineText[firstIndexInLine];
  const c4 = li.lineText[secondIndexInLine];
  const last = sub.baseIndexes[sub.baseIndexes.length - 1];
  if (c4 === "ق" && last === secondMatchIndex) return forbidden;
  if (c3 === "ل" && (has("كدذة", c4) || (c4 === "ه" && last === secondMatchIndex))) return forbidden;
  if (has("ئبتثنيى", c3) && sub.baseIndexes[0] !== firstMatchIndex && has("رز", c4)) return forbidden;

  const secondNew: Feat[] = [];
  let cv01Value = 0;
  const firstApplied: AppliedFeature[] = [{
    feature: { name: "cv01", value: 1 }, calcNewValue: (prev, curr) => {
      cv01Value = Math.min((prev || 0) + curr, 6);
      return cv01Value;
    },
  }];
  const BEH = "بتثنيئ", JHK = "جحخ";
  if (has(BEH, c3)) firstApplied.push({ feature: { name: "cv10", value: 1 } });
  const finalSubWordMatch = last === secondMatchIndex;
  const initial = sub.baseIndexes[0] === firstMatchIndex;
  const pair = (tag: string) => {
    firstApplied.push({ feature: { name: tag, value: 1 } });
    secondNew.push({ name: tag, value: 1 });
  };
  // decomposition: break the pair's ligature before stretching it
  if (c3 === "ه" && c4 === "م" && finalSubWordMatch) pair("cv11");
  else if (has(BEH, c3) && initial && has(JHK, c4)) pair("cv12");
  else if (c3 === "م" && initial && has(JHK, c4)) pair("cv13");
  else if (has("فق", c3) && initial && has(JHK, c4)) pair("cv14");
  else if (c3 === "ل" && initial && has(JHK, c4)) pair("cv15");
  else if (has("عغ", c3) && initial && (has("آادذٱأإل", c4) || (has(BEH, c4) && has("سش", sub.baseText[2])))) pair("cv16");
  else if (has(JHK, c3)) {
    if (has("آادذٱأإل", c4)
      || (has("هة", c4) && finalSubWordMatch)
      || (has(BEH, c4) && sub.baseIndexes[sub.baseIndexes.length - 2] === secondMatchIndex && has("رزن", sub.baseText[sub.baseText.length - 1]))) pair("cv16");
    else if (initial && c4 === "م") pair("cv18");
  } else if (has("سشصض", c3) && has("رز", c4)) pair("cv17");

  const firstNew = mergeFeatures(firstPrev, firstApplied);
  const cv02Value = has(FINAL_ASCENDANT, c4) && finalSubWordMatch ? cv01Value : 2 * cv01Value;
  secondNew.push({ name: "cv02", value: cv02Value });
  temp.set(firstIndexInLine, firstNew);
  temp.set(secondIndexInLine, secondNew);
  return tryApplyFeatures(wordIndex, ji, temp, step);
}

function applyKaf(li: LineTextInfo, ji: JustInfo, wordIndex: number, subWordIndex: number, firstSub: number, secondSub: number): Applied {
  const step = `f${subWordIndex}.${firstSub}.${secondSub}`;
  if (knownOverflow(ji, wordIndex, step)) return Applied.Forbidden;
  const wordInfo = li.wordInfos[wordIndex];
  const sub = wordInfo.subwords[subWordIndex];
  const firstIndexInLine = wordInfo.startIndex + sub.baseIndexes[firstSub];
  const secondIndexInLine = wordInfo.startIndex + sub.baseIndexes[secondSub];
  const temp = new Map(ji.fontFeatures);
  const firstPrev = temp.get(firstIndexInLine);
  const secondPrev = temp.get(secondIndexInLine);
  temp.set(firstIndexInLine, mergeFeatures(firstPrev, [{ feature: { name: "cv03", value: 1 }, calcNewValue: () => 1 }]));
  const secondNew = mergeFeatures(secondPrev, [{ feature: { name: "cv03", value: 1 }, calcNewValue: () => 1 }]);
  temp.set(secondIndexInLine, secondNew);
  const fathaIndex = fathaAfter(li, firstIndexInLine);
  if (fathaIndex !== undefined) {
    // as DigitalKhatt: the level read from the second letter's features
    const cv01Value = secondNew.find((a) => a.name === "cv01")?.value || 0;
    temp.set(fathaIndex, [{ name: "cv01", value: 1 + Math.floor(cv01Value / 3) }]);
  }
  return tryApplyFeatures(wordIndex, ji, temp, step);
}

const KR = "بتثنيئ" + "جحخ" + "سش" + "صض" + "طظ" + "عغ" + "فق" + "م" + "ه";
const KL = "ئبتثني" + "جحخ" + "طظ" + "عغ" + "فق" + "ةلم" + "رز";
const KL_NO_REH = KL.replace("رز", "");
const MEDI_LEFT_ASCENDANT = "ل";
const BEH_BEH = "^.+(?<k1>[بتثنيسشصض][بتثنيم]).+$";
/** Experimental2's bāʾ pair (StretchType::BehNonGreedy): the first pair from the sub-word's start, not the last. */
const BEH_BEH_FIRST = "^.+?(?<k1>[بتثنيسشصض][بتثنيم]).+$";
const FINA_ASC = `(?<k1>[${KR}][آادذٱأإكلهة])$`;
const REH = `(?<k1>[${KR}][رز])`;
const OTHER = `(?<k1>[${KR}](?:[${MEDI_LEFT_ASCENDANT}]|[${KL_NO_REH}]))`;
const re = (s: string) => new RegExp(s, "gdu");
const KASHIDA_RES: Record<number, RegExp[]> = {
  [Stretch.Beh]: [re(BEH_BEH)],
  [Stretch.FinaAscendant]: [re("^.*" + FINA_ASC)],
  [Stretch.OtherKashidas]: [re(".*" + REH), re(".*" + OTHER)],
  [Stretch.Kaf]: [re("^.*(?<k1>[ك].).*$")],
  [Stretch.SecondKashidaNotSameSubWord]: [re(BEH_BEH), re("^.*" + FINA_ASC), re(".*" + REH), re(".*" + OTHER)],
  [Stretch.SecondKashidaSameSubWord]: [re(BEH_BEH), re(FINA_ASC), re(REH), re(OTHER)],
};
/** Experimental2's BehNonGreedy pass: its own expression, recorded as a Beh kashida (FeatureJustifier.cpp
 *  applyKashidasSubWords: `type = StretchType::Beh`). */
const BEH_FIRST_RES: RegExp[] = [re(BEH_BEH_FIRST)];

/** One kashida pass: `nbLevels` rounds over the words, one pair per word per round. True: a step overflowed. */
function applyKashidasSubWords(li: LineTextInfo, ji: JustInfo, type: Stretch, nbLevels: number, exprs = KASHIDA_RES[type]): boolean {
  const matchresult = li.wordInfos.map((w) => matchSubWords(w, exprs));
  for (let level = 1; level <= nbLevels; level++) {
    for (let wordIndex = 0; wordIndex < li.wordInfos.length; wordIndex++) {
      const subWordsMatch = matchresult[wordIndex];
      const wordLayout = ji.layoutResults[wordIndex];
      const t1 = wordLayout.appliedKashidas.get(Stretch.Beh);
      const t2 = wordLayout.appliedKashidas.get(Stretch.FinaAscendant);
      const t3 = wordLayout.appliedKashidas.get(Stretch.OtherKashidas);
      const t5 = wordLayout.appliedKashidas.get(Stretch.SecondKashidaNotSameSubWord);
      if (type === Stretch.Beh && (t2 || t3)) continue;
      if (type === Stretch.FinaAscendant && (t1 || t3)) continue;
      if (type === Stretch.OtherKashidas && (t1 || t2)) continue;
      let done = false;
      for (let i = subWordsMatch.subWordIndexes.length - 1; i >= 0 && !done; i--) {
        const subWordIndex = subWordsMatch.subWordIndexes[i];
        for (const match of subWordsMatch.matches[subWordIndex]) {
          const group = match?.indices?.[1];
          if (!group) continue;
          const firstSub = group[0], secondSub = firstSub + 1;
          if (type === Stretch.SecondKashidaNotSameSubWord) {
            const t123 = t1 || t2 || t3;
            if (t123 && t123[0] === subWordIndex) continue;
          } else if (type === Stretch.SecondKashidaSameSubWord) {
            const t123 = t1 || t2 || t3;
            if (t123 && t123[0] === subWordIndex && t123[1] === firstSub) continue;
            if (t5 && t5[0] === subWordIndex && t5[1] === firstSub) continue;
          }
          const r = type === Stretch.Kaf
            ? applyKaf(li, ji, wordIndex, subWordIndex, firstSub, secondSub)
            : applyKashida(li, ji, wordIndex, subWordIndex, firstSub, secondSub);
          if (r === Applied.Positive) wordLayout.appliedKashidas.set(type, [subWordIndex, firstSub]);
          else if (r === Applied.Overflow) return true;
          else if (r === Applied.Forbidden) continue;
          done = true;
          break;
        }
      }
    }
  }
  return false;
}

function applyAlternate(li: LineTextInfo, ji: JustInfo, wordIndex: number, indexInLine: number): Applied {
  const step = `a${indexInLine}`;
  if (knownOverflow(ji, wordIndex, step)) return Applied.Forbidden;
  const temp = new Map(ji.fontFeatures);
  const prev = temp.get(indexInLine);
  // as DigitalKhatt: a letter that already received a kashida (cv02) gets no alternate
  if ((prev?.find((a) => a.name === "cv02")?.value || 0) > 0) return Applied.Forbidden;
  const next = mergeFeatures(prev, [{ feature: { name: "cv01", value: 1 }, calcNewValue: (p, c) => Math.min((p || 0) + c, 12) }]);
  temp.set(indexInLine, next);
  const fathaIndex = fathaAfter(li, indexInLine);
  if (fathaIndex !== undefined) {
    const v = next.find((a) => a.name === "cv01")?.value || 0;
    temp.set(fathaIndex, [{ name: "cv01", value: 1 + Math.floor(v / 3) }]);
  }
  return tryApplyFeatures(wordIndex, ji, temp, step);
}

const altRes = new Map<string, RegExp[]>();
/** One alternates pass: final letters of `chars` (last letter of a sub-word) widen by a cv01 level per round. */
function applyAlternatesSubWords(li: LineTextInfo, ji: JustInfo, chars: string, nbLevels: number): boolean {
  let res = altRes.get(chars);
  if (!res) altRes.set(chars, (res = [re(`^.*(?<alt>[${chars}])$`)]));
  const matchresult = li.wordInfos.map((w) => matchSubWords(w, res));
  for (let level = 1; level <= nbLevels; level++) {
    for (let wordIndex = 0; wordIndex < li.wordInfos.length; wordIndex++) {
      const wordInfo = li.wordInfos[wordIndex];
      const subWordsMatch = matchresult[wordIndex];
      for (let i = subWordsMatch.subWordIndexes.length - 1; i >= 0; i--) {
        const subWordIndex = subWordsMatch.subWordIndexes[i];
        const alt = subWordsMatch.matches[subWordIndex][0]?.indices?.[1];
        if (!alt) continue;
        const indexInLine = wordInfo.startIndex + wordInfo.subwords[subWordIndex].baseIndexes[alt[0]];
        const r = applyAlternate(li, ji, wordIndex, indexInLine);
        if (r === Applied.Overflow) return true;
        else if (r === Applied.Forbidden) continue;
        else break;
      }
    }
  }
  return false;
}

const ALT1 = "بتثكن";
const ALT2 = "ىصضسشفقيئ";

type Pass = readonly ["kashida", string, number] | readonly ["alternate", string, number];
/** The passes, in DigitalKhatt's order (applyExperimentalJust): [kind, letters or kashida type, levels]. */
export const PASSES: readonly Pass[] = [
  ["kashida", "Beh", 2], ["alternate", ALT1, 2], ["kashida", "FinaAscendant", 3], ["kashida", "OtherKashidas", 2],
  ["alternate", ALT2, 2], ["kashida", "Kaf", 1], ["kashida", "Beh", 1], ["alternate", ALT1, 1],
  ["kashida", "FinaAscendant", 1], ["kashida", "OtherKashidas", 1], ["alternate", ALT2, 1], ["alternate", ALT1, 2],
  ["alternate", ALT2 + ALT1, 2], ["kashida", "Beh", 1], ["kashida", "FinaAscendant", 1], ["kashida", "OtherKashidas", 1],
  ["alternate", ALT2 + ALT1, 2], ["kashida", "SecondKashidaNotSameSubWord", 2], ["kashida", "SecondKashidaSameSubWord", 2],
];
/**
 * The passes in DigitalKhatt's newer order, Experimental2 (libdigitalkhatt FeatureJustifier.cpp
 * applyExperimental2Just, master 340dc580, the order its site runs: quranshaper.h JustType::Experimental2). Against
 * PASSES: the bāʾ pair is the first from the sub-word's start (BehFirst, `^.+?`), final ascendants get one level
 * before the kāf and two after it, and the kāf comes 4th instead of 6th. The rest is the same chain.
 * (JustifyOptions.passOrder "experimental2"; trial build/print_sheets/justify/order/.)
 */
export const PASSES2: readonly Pass[] = [
  ["kashida", "BehFirst", 2], ["alternate", ALT1, 2], ["kashida", "FinaAscendant", 1], ["kashida", "Kaf", 1],
  ["kashida", "FinaAscendant", 2], ["kashida", "OtherKashidas", 2], ["alternate", ALT2, 2], ["kashida", "BehFirst", 1],
  ["alternate", ALT1, 1], ["kashida", "FinaAscendant", 1], ["kashida", "OtherKashidas", 1], ["alternate", ALT2, 1],
  ["alternate", ALT1, 2], ["alternate", ALT2 + ALT1, 2], ["kashida", "BehFirst", 1], ["kashida", "FinaAscendant", 1],
  ["kashida", "OtherKashidas", 1], ["alternate", ALT2 + ALT1, 2], ["kashida", "SecondKashidaNotSameSubWord", 2],
  ["kashida", "SecondKashidaSameSubWord", 2],
];
/** The pass list a fit runs (JustifyOptions.passOrder). */
export function passesFor(opt: JustifyOptions): readonly Pass[] {
  return opt.passOrder === "experimental2" ? PASSES2 : PASSES;
}
const STRETCH: Record<string, Stretch> = {
  Beh: Stretch.Beh, BehFirst: Stretch.Beh, FinaAscendant: Stretch.FinaAscendant, OtherKashidas: Stretch.OtherKashidas, Kaf: Stretch.Kaf,
  SecondKashidaNotSameSubWord: Stretch.SecondKashidaNotSameSubWord, SecondKashidaSameSubWord: Stretch.SecondKashidaSameSubWord,
};

function applyExperimentalJust(li: LineTextInfo, ji: JustInfo, passes: readonly Pass[] = PASSES): number {
  // the first pass that overflows ends it (DigitalKhatt chains the passes with ||)
  for (let k = 0; k < passes.length; k++) {
    const [kind, arg, levels] = passes[k];
    ji.kind = kind;
    const stop = kind === "kashida"
      ? applyKashidasSubWords(li, ji, STRETCH[arg], levels, arg === "BehFirst" ? BEH_FIRST_RES : undefined)
      : applyAlternatesSubWords(li, ji, arg, levels);
    if (stop) return k;
  }
  return passes.length;
}

// --- justifyLine ---------------------------------------------------------------------------------

/** What justification did to a line (for reports and the draw list). */
export interface JustInfoOut {
  mode: "stretch" | "shrink";
  /** Plain and āyah space widths, font units (before xScale). */
  simpleSpacing: number;
  ayaSpacing: number;
  /** The space caps in step 1, font units added. */
  capSimple: number;
  capAya: number;
  /** Step 3 gave spaces more than their cap. */
  overCap: boolean;
  /** Step 2 ended at this pass (index into the fit's pass list, `passesFor`) by overflow; its length when every
   *  pass ran. */
  stoppedAt: number;
  /** DEVIATION (stretch), present only with skipOverflow: steps skipped because they would overflow, and steps kept
   *  by kind (a kashida step is one cv02/cv03 level on a letter pair, an alternate step one cv01 level). */
  skipped?: number;
  steps?: { kashida: number; alternate: number };
  xScale: number;
  /** Per feature tag: the highest value applied on the line. */
  features: Record<string, number>;
  /** The line had no space to give the rest to (DigitalKhatt divides by zero there). */
  noSpace: boolean;
  /** DEVIATION (shrink): font units taken from the average space before scaling (spaceFloor). */
  tightened: number;
  /** DEVIATION (shrink): words narrowed by the shrink features. */
  shrinkWords: number;
}

export interface JustifyOptions {
  /** Whole-line features for a line (none by default; dkBismLineFeatures is DigitalKhatt's table). */
  lineFeatures?: (ctx: FitContext) => FeatureRange[] | undefined;
  /**
   * DEVIATION (shrink): an overfull line first tightens its spaces, all by the same amount, until the ink of two
   * neighbouring words would come closer than `spaceFloor` font units (a word's own overhang into the gap counts:
   * gap ≥ spaceFloor − the two words' side bearings, and ≥ 0); only what is left is taken by the horizontal scale.
   * Undefined: DigitalKhatt (no space ever below the natural space).
   */
  spaceFloor?: number;
  /**
   * DEVIATION (shrink): OpenType features tried on an overfull line before its spaces tighten, word by word from the
   * line's start, each kept if it narrows the word, until the line fits (the font's `shr1`: dāl and yāʾ / nūn,
   * rāʾ and wāw, fāʾ and ḥāʾ drawn closer). Stock HarfBuzz runs them; DigitalKhatt's code never asks for them.
   */
  shrinkFeatures?: readonly string[];
  /**
   * DEVIATION (ṣilah): font units added to the gap after a word whose last ink (leftmost glyph) is the small wāw
   * U+06E5 or small yāʾ U+06E6. The font draws them as spacing glyphs whose ink fills their advance, so with no
   * bearing they sit a bare space from the next word. Applied at every width (natural, stretched, tightened).
   */
  silahPad?: number;
  /**
   * DEVIATION (stretch): a kashida or alternate step that would take the line past its target is skipped, and the
   * passes go on with the remaining steps, in DigitalKhatt's order, instead of ending the whole stretch there. The
   * spaces take only what no step can fill. Off: DigitalKhatt (the first such step ends step 2, and a too-wide step
   * early in the order, such as a kāf's, leaves the rest to the spaces: Ḥafṣ p145:14 at 4.7× the natural space).
   */
  skipOverflow?: boolean;
  /**
   * DEVIATION (pause signs): the pause sign drawn in the gap after its word, that gap kept at its floor (`Run.gapMin`).
   * Off: DigitalKhatt (the sign in the word, where the font sets it).
   */
  pauseGap?: boolean;
  /**
   * The order of the stretch passes: "experimental" (default, PASSES: just.service.ts's applyExperimentalJust) or
   * "experimental2" (PASSES2: DigitalKhatt's newer order, the one its site's engine runs). A trial option
   * (build/print_sheets/justify/order/); the default is unchanged.
   */
  passOrder?: "experimental" | "experimental2";
}

/** The fit this renderer uses by default: DigitalKhatt's, plus the DEVIATIONs above that keep the page's
 *  proportions (decided values; build/justify_options.md has the measurements). */
export const DEFAULT_JUSTIFY: Readonly<JustifyOptions> = { spaceFloor: 50, silahPad: 60, skipOverflow: true, pauseGap: true };
/** DigitalKhatt's fit exactly as ported (no space tightening, no shrink feature, no ṣilah pad). */
export const DK_JUSTIFY: Readonly<JustifyOptions> = {};

/** DigitalKhatt sets `bism` (the Fātiḥah basmalah forms) on the second line of pages 1 and 2.
 *  DEVIATION: not used by default. Its forms are kerned against each other across the spaces (lookup
 *  basmalafatiha.kern), which needs the line shaped as one buffer; shaped word by word, as we draw, page 1 line 2
 *  grows from 8,214 to 9,393 units (DigitalKhatt's whole-line shaping: 7,643). */
export const dkBismLineFeatures = (ctx: FitContext): FeatureRange[] | undefined =>
  (ctx.page === 1 || ctx.page === 2) && ctx.line?.n === 2 ? [{ tag: "bism", value: 1 }] : undefined;

/** The ṣilah's small wāw and yāʾ (U+06E5, U+06E6) as glyphs, per shaper. */
const silahGlyphs = new WeakMap<object, Set<number>>();
/** A run's ink side bearings, font units (positive: white inside its advance; negative: ink past it): [right (its
 *  start), left (its end)], and the glyph whose ink reaches furthest left. */
function bearings(shaper: FitContext["shaper"], run: Run): { start: number; end: number; leftGlyph: number } {
  let L = Infinity, R = -Infinity, leftGlyph = -1;
  for (const p of run.pieces) {
    const b = shaper.inkBounds(p.g);
    if (b[0] === b[2]) continue;
    const x0 = p.x + b[0] * p.scale, x1 = p.x + b[2] * p.scale;
    if (x0 < L) { L = x0; leftGlyph = p.g; }
    R = Math.max(R, x1);
  }
  return Number.isFinite(L) ? { start: run.advance - R, end: L, leftGlyph } : { start: 0, end: 0, leftGlyph };
}
function endsInSilah(shaper: FitContext["shaper"], run: Run): boolean {
  let set = silahGlyphs.get(shaper);
  if (!set) {
    set = new Set([shaper.glyphOf(0x06e5), shaper.glyphOf(0x06e6)].filter((g): g is number => g !== undefined));
    silahGlyphs.set(shaper, set);
  }
  return run.kind === "word" && set.has(bearings(shaper, run).leftGlyph);
}

/** Lower every gap by the same amount `d`, none below its minimum, so that they lose `need` in all (water-filling).
 *  Returns the new gaps; when even all minima are not enough, every gap is at its minimum. */
function tighten(gaps: readonly number[], mins: readonly number[], need: number): number[] {
  const room = gaps.map((g, k) => Math.max(0, g - mins[k]));
  const total = room.reduce((a, r) => a + r, 0);
  if (total <= need) return gaps.map((g, k) => g - room[k]);
  // find d with Σ min(room_k, d) = need
  const sorted = [...room].sort((x, y) => x - y);
  let acc = 0, d = 0;
  for (let k = 0; k < sorted.length; k++) {
    const left = sorted.length - k;
    if (acc + sorted[k] * left >= need) { d = (need - acc) / left; break; }
    acc += sorted[k];
  }
  return gaps.map((g, k) => g - Math.min(room[k], d));
}

/** Justify one line of runs to ctx.target. Returns the fit and what was done. */
export function justify(runs: Run[], ctx: FitContext, opt: JustifyOptions = {}): Fit & { just: JustInfoOut } {
  const { shaper, space: spaceWidth, target: desiredWidth } = ctx;
  const globalFeatures = opt.lineFeatures?.(ctx) ?? [];
  const li = analyze(runs, globalFeatures);
  /** DEVIATION (shrink): whole-word features per word (shrinkFeatures). */
  const wordFeatures = new Map<number, FeatureRange[]>();
  const shape = (w: number, feats: Map<number, Feat[]> | null) => {
    const wi = li.wordInfos[w], run = runs[w];
    const fs: FeatureRange[] = [...globalFeatures, ...(wordFeatures.get(w) ?? [])];
    if (feats) {
      for (let i = wi.startIndex; i <= wi.endIndex; i++) {
        for (const f of feats.get(i) ?? []) fs.push({ tag: f.name, value: f.value, start: i - wi.startIndex, end: i - wi.startIndex + 1 });
      }
    }
    const dot = run.item.t === "word" && run.item.text != null ? run.item.dot : undefined;
    const taqlil = run.item.t === "word" && run.item.text != null ? run.item.taqlil : undefined;
    return { fs, ...pieces(shaper, run.text, fs.length ? fs : undefined, DOT, dot, taqlil) };
  };
  /** A word's advance under the features: `shape`'s, without building its pieces when the word has no standalone-dot
   *  letter and its shaping no tatweel glyph (then `pieces`' advance is the shaped advance exactly). */
  const tatweel = shaper.glyphOf(0x0640);
  const wordWidth = (w: number, feats: Map<number, Feat[]> | null) => {
    const run = runs[w], dot = run.item.t === "word" && run.item.text != null ? run.item.dot : undefined;
    // (the small alif with the tas-h\u012Bl dot is shaped through `pieces` too: layout.ts SEAT)
    if (dot?.length || run.text.includes("\u06DC") || (run.text.includes("\u06EC") && run.text.includes("\u0670"))) {
      return shape(w, feats).advance;
    }
    const wi = li.wordInfos[w];
    const fs: FeatureRange[] = [...globalFeatures, ...(wordFeatures.get(w) ?? [])];
    if (feats) {
      for (let i = wi.startIndex; i <= wi.endIndex; i++) {
        for (const f of feats.get(i) ?? []) fs.push({ tag: f.name, value: f.value, start: i - wi.startIndex, end: i - wi.startIndex + 1 });
      }
    }
    const sh = shaper.shapeWord(run.text, fs.length ? fs : undefined);
    // `pieces` turns any tatweel glyph into a dot slot of its own width: measure those words through it
    if (sh.glyphs.some((g) => g.g === tatweel)) return shape(w, feats).advance;
    return sh.advance;
  };
  const layoutResults: LayoutResult[] = runs.map((r, w) => ({
    parWidth: globalFeatures.length ? shape(w, null).advance : r.advance, appliedKashidas: new Map(),
  }));
  // DEVIATION (ṣilah): a fixed extra on the gap after a word ending in the ṣilah's small letter
  const silah = li.gapTypes.map((_, k) => (opt.silahPad && endsInSilah(shaper, runs[k]) ? opt.silahPad : 0));
  // DEVIATION (pause signs): a gap carrying a pause sign starts at its floor
  const gapMin = li.gapTypes.map((_, k) => (opt.pauseGap ? runs[k].gapMin ?? 0 : 0));
  const extra = silah.map((x, k) => Math.max(x, gapMin[k] - spaceWidth));
  const extraSum = extra.reduce((a, x) => a + x, 0);
  // DEVIATION (measure): DigitalKhatt measures the line shaped as one buffer; we shape and draw word by word, so
  // the line's width is its words' advances plus one space between each (layout.ts naturalWidth).
  let currentLineWidth = layoutResults.reduce((a, l) => a + l.parWidth, 0) + spaceWidth * Math.max(0, runs.length - 1) + extraSum;
  const nSpaces = li.ayaSpaces + li.simpleSpaces;
  let xScale = 1, simpleSpacing = spaceWidth, ayaSpacing = spaceWidth;
  const maxStretchBySpace = Math.min(100, spaceWidth * 1);
  const maxStretchByAyaSpace = Math.min(200, spaceWidth * 2);
  const out: JustInfoOut = {
    mode: "stretch", simpleSpacing, ayaSpacing, capSimple: maxStretchBySpace, capAya: maxStretchByAyaSpace, overCap: false,
    stoppedAt: -1, xScale, features: {}, noSpace: false, tightened: 0, shrinkWords: 0,
  };
  let fontFeatures = new Map<number, Feat[]>();
  /** Set by the shrink path: the gaps as tightened (font units, before xScale). */
  let tightGaps: number[] | null = null;
  if (desiredWidth - currentLineWidth <= 0 && opt.shrinkFeatures?.length) {
    // DEVIATION (shrink): the shrink features, word by word, while the line is over its target
    const fr = opt.shrinkFeatures.map((tag) => ({ tag, value: 1 }));
    for (let w = 0; w < runs.length && currentLineWidth > desiredWidth; w++) {
      if (runs[w].kind !== "word") continue;
      wordFeatures.set(w, fr);
      const nw = shape(w, null).advance;
      if (nw < layoutResults[w].parWidth) {
        currentLineWidth += nw - layoutResults[w].parWidth;
        layoutResults[w].parWidth = nw;
        out.shrinkWords++;
      } else wordFeatures.delete(w);
    }
  }
  if (desiredWidth - currentLineWidth > 0) {
    const maxStretch = maxStretchBySpace * li.simpleSpaces + maxStretchByAyaSpace * li.ayaSpaces;
    const stretch = Math.min(desiredWidth - currentLineWidth, maxStretch);
    const spaceRatio = maxStretch !== 0 ? stretch / maxStretch : 0;
    let simpleSpaceWidth = spaceWidth + spaceRatio * maxStretchBySpace;
    let ayaSpaceWidth = spaceWidth + spaceRatio * maxStretchByAyaSpace;
    currentLineWidth += stretch;
    // a line that the shrink features brought under its target takes the rest in its spaces, no feature pass
    if (desiredWidth > currentLineWidth && !out.shrinkWords) {
      const ji: JustInfo = {
        textLineWidth: currentLineWidth, fontFeatures, layoutResults, desiredWidth,
        width: (w, feats) => wordWidth(w, feats),
        skipOverflow: !!opt.skipOverflow, skipped: 0, steps: { kashida: 0, alternate: 0 }, kind: "kashida",
        wordVersion: runs.map(() => 0), overflowed: new Map(),
      };
      out.stoppedAt = applyExperimentalJust(li, ji, passesFor(opt));
      if (opt.skipOverflow) { out.skipped = ji.skipped; out.steps = ji.steps; }
      currentLineWidth = ji.textLineWidth;
      fontFeatures = ji.fontFeatures;
    }
    if (desiredWidth > currentLineWidth) {
      if (nSpaces > 0) {
        const addToSpace = (desiredWidth - currentLineWidth) / nSpaces;
        simpleSpaceWidth += addToSpace;
        ayaSpaceWidth += addToSpace;
        out.overCap = addToSpace > 1e-9 && !out.shrinkWords;
      } else {
        out.noSpace = true;
      }
    }
    simpleSpacing = simpleSpaceWidth;
    ayaSpacing = ayaSpaceWidth;
    if (out.shrinkWords) out.mode = "shrink";
  } else {
    out.mode = "shrink";
    if (opt.spaceFloor !== undefined && nSpaces > 0) {
      // DEVIATION (shrink): tighten the spaces down to the ink clearance before any scale
      const shaped = runs.map((r, w) => (wordFeatures.has(w) ? { ...r, ...shape(w, null) } : r));
      const bs = shaped.map((r) => bearings(shaper, r));
      const gaps0 = li.gapTypes.map((_, k) => spaceWidth + extra[k]);
      const mins = gaps0.map((_, k) => Math.max(0, opt.spaceFloor! + silah[k] - bs[k].end - bs[k + 1].start, gapMin[k]));
      tightGaps = tighten(gaps0, mins, currentLineWidth - desiredWidth);
      const lost = gaps0.reduce((a, g) => a + g, 0) - tightGaps.reduce((a, g) => a + g, 0);
      currentLineWidth -= lost;
      out.tightened = lost / nSpaces;
    }
    xScale = currentLineWidth > desiredWidth ? desiredWidth / currentLineWidth : 1;
    if (tightGaps) {
      const plain = tightGaps.filter((_, k) => li.gapTypes[k] === SpaceType.Simple), aya = tightGaps.filter((_, k) => li.gapTypes[k] === SpaceType.Aya);
      if (plain.length) simpleSpacing = plain.reduce((a, g) => a + g, 0) / plain.length;
      if (aya.length) ayaSpacing = aya.reduce((a, g) => a + g, 0) / aya.length;
    }
  }
  Object.assign(out, { simpleSpacing, ayaSpacing, xScale });
  for (const fs of fontFeatures.values()) for (const f of fs) out.features[f.name] = Math.max(out.features[f.name] ?? 0, f.value);
  for (const fs of wordFeatures.values()) for (const f of fs) out.features[f.tag] = Math.max(out.features[f.tag] ?? 0, f.value);

  const fitted: Run[] = runs.map((run, w) => {
    const wi = li.wordInfos[w];
    let any = globalFeatures.length > 0 || wordFeatures.has(w);
    for (let i = wi.startIndex; i <= wi.endIndex && !any; i++) if (fontFeatures.get(i)?.length) any = true;
    if (!any) return run;
    const s = shape(w, fontFeatures);
    return { ...run, pieces: s.pieces, advance: s.advance, features: s.fs };
  });
  const gaps = tightGaps ?? li.gapTypes.map((t, k) => (t === SpaceType.Aya ? ayaSpacing : simpleSpacing) + extra[k]);
  const width = (fitted.reduce((a, r) => a + r.advance, 0) + gaps.reduce((a, g) => a + g, 0)) * xScale;
  const start = ctx.centred ? (desiredWidth - width) / 2 : 0;
  return { runs: fitted, gaps, start, xScale, just: out };
}

/** The justifier as layout's FitLine: text lines (full and `width` lines) are justified to their target; sūrah
 *  headers have no runs and basmalah lines are left as they were (natural width, centred). */
export function fitJustified(opt: JustifyOptions = DEFAULT_JUSTIFY): FitLine {
  const f: FitLine = (runs, ctx) => (ctx.type === "text" && runs.length ? justify(runs, ctx, opt) : fitNatural(runs, ctx));
  f.pause = opt.pauseGap ? "gap" : "word";
  return f;
}
/** The default fit (DEFAULT_JUSTIFY). */
export const fitMadina: FitLine = fitJustified(DEFAULT_JUSTIFY);
/** DigitalKhatt's justification exactly as ported (DK_JUSTIFY). */
export const fitDigitalKhatt: FitLine = fitJustified(DK_JUSTIFY);
