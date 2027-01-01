/** The code points of a word's letters and marks, and what they say of its letters: which join, which is whose. */

export const MARK = /^\p{Mn}$/u;
export const TATWEEL = 0x0640, DOT_SIGN = 0x06ec;
export const SMALL_SIN = 0x06dc, DAMMA = 0x064f;
export const DAGGER = 0x0670, ALIF = 0x0627, IMALA = 0x065c, CGJ = "\u034f";
export const WAW = 0x0648, ZERO = 0x0652;
/** The letters that do not join the next one: room can be made on the line after them without cutting a stroke. */
export const NO_JOIN = /[اأإآٱدذرزوؤء]/u;
export const isImala = (c: string) => { const v = c.codePointAt(0); return v === IMALA || v === 0x06ea; };
export const HIGH_WAW = 0x08f3, HIGH_YA = 0x06e7, ALIF_MAQSURA = 0x0649;

// Arabic joining types (Unicode ArabicShaping.txt), for the letters the spine and the engine write. Dual-joining
// (tatweel left out: here it is only the tas-hīl dot letter's, which joins nothing) and right-joining letters.
export const DUAL_JOINING = /^[\u0626\u0628\u062a-\u062e\u0633-\u063a\u0641-\u0647\u0649\u064a\u066e\u066f\u0678-\u0687\u069a-\u06bf\u06c1\u06c2\u06cc\u06ce\u06d0\u06d1\u06fa-\u06fc\u06ff]$/u;
export const RIGHT_JOINING = /^[\u0622-\u0625\u0627\u0629\u062f-\u0632\u0648\u0671-\u0673\u0675-\u0677\u0688-\u0699\u06c0\u06c3-\u06cb\u06cd\u06cf\u06d2\u06d3\u06d5\u06ee\u06ef]$/u;

/**
 * Code point index of a letter → the colour of the letter after it, where that letter is coloured otherwise and joins
 * it: the stroke into a letter is drawn by the glyph before it (DigitalKhatt's glyphs carry their exit stroke at their
 * left end, lengthened there by the kashida features), so a coloured letter's entry takes its colour from that glyph's
 * connector (`exitEnd`). Marks are skipped (they join nothing and break no join). An alif takes no stroke: its glyph
 * has its own foot, and the prints colour the alif alone (Abū Jaʿfar p247 تَاوِيلُ).
 */
const ALIF_LETTER = /^[\u0622\u0623\u0625\u0627\u0671]$/u;
export function joinColours(cps: readonly string[], colourAt: readonly (string | undefined)[]): Map<number, string> {
  const out = new Map<number, string>();
  let prev = -1;
  cps.forEach((c, i) => {
    if (MARK.test(c)) return;
    const col = colourAt[i];
    if (prev >= 0 && col !== undefined && col !== colourAt[prev] && DUAL_JOINING.test(cps[prev]) && !ALIF_LETTER.test(c) &&
      (DUAL_JOINING.test(c) || RIGHT_JOINING.test(c))) out.set(prev, col);
    prev = i;
  });
  return out;
}

/** Letter index per code point: a base and the marks (category Mn) after it (mushaf_core.text.clusters). */
export function letterIndex(cps: readonly string[]): number[] {
  const out: number[] = [];
  let k = -1;
  for (const c of cps) {
    if (!(MARK.test(c) && k >= 0)) k++;
    out.push(k);
  }
  return out;
}
export const PAUSE = /^[\u06d6-\u06db]$/u;
