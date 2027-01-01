/**
 * The look: colours and mark geometry, passed to layout as data. The colour table is provisional (one colour per feature
 * family, matched by category prefix; #76923c is the decided imālah green), those under 3:1 on the page darkened,
 * each in its own hue and apart from the rest (test/colours.test.ts). Nothing here is a qirāʾāt rule: it maps a rule's
 * (cat, wajh) label from the page view to a colour.
 */

export type ColourEntry = readonly [prefix: string, colour: string | Readonly<Record<string, string>>];

export interface Style {
  ink: string;
  /** A farsh word with no written text: Ḥafṣ's text drawn in this colour. */
  missing: string;
  /** A farsh word: the letters that differ from Ḥafṣ's (`diff`), and the dashed bar of a farsh word with none. */
  farsh: string;
  colours: readonly ColourEntry[];
  /** A category no prefix matches. */
  fallback: string;
  /** A wajh a per-wajh entry doesn't list. */
  wajhFallback: string;
  bar: {
    /** Bar distance below the baseline, font units. */
    offset: number;
    /** Extra distance per further bar on the same word, px. */
    step: number;
    /** A bar stops this far (px, at most a fifth of the word) short of each end of its word. */
    inset: number;
    width: number;
    dash: readonly [number, number];
    /** The font of the page's own text (line numbers, the legend); nothing is written under a word. */
    labelFont: string;
  };
  /** The letters that would be coloured are drawn in ink with a line under them, as thick as a bar (`LETTER_LINE` in layout/over.ts; the page in
   *  black and white, src/mono.ts). */
  letterLine?: boolean;
  lineNumbers: { size: number; colour: string; x: number } | null;
  /** The sajdah line: height above the baseline and thickness, font units (DigitalKhatt's page_view.ts: 1200, 60). */
  overline: { y: number; width: number };
  /** The sūrah header: its rules (`outer`, `inner`, `gap`, px), its height (of the line box), the cartouche's width (of
   *  the text's), the name's size (× the text's); the colours of the rules, the ground, and the cartouche and stars.
   *  `shared`: a header with the basmalah in it: the widths of its cartouche and of the two beside it, and the sizes of the
   *  name and of the basmalah. */
  header: { outer: number; inner: number; gap: number; height: number; cartouche: number; nameScale: number; rule: string; ground: string; panel: string;
    shared: { cartouche: number; side: number; nameScale: number; textScale: number } };
  /** The rukūʿ marks: the small ع in the text (× the text's size; its gap above the run's ink, font units), the margin
   *  stack (its height as a fraction of the line box: a little over it, but within it beside a neighbouring line's;
   *  digit sizes and gaps relative to the ع, font units; where the āyāt count sits in the ع's ink box: `insideX` from
   *  its left, `insideY` down from its top, fractions).
   *  `frameScale` is the top and bottom numbers' size the stack is fitted to its line box and column with (so the ع
   *  and the āyāt count keep their size); `digitScale` is the size they are drawn at. */
  ruku: { colour: string; textScale: number; textGap: number; height: number; frameScale: number; digitScale: number;
    insideScale: number; stackGap: number; sideGap: number; insideX: number; insideY: number };
}

export const SLICE_STYLE: Style = {
  ink: "#000000",
  missing: "#aaaaaa",
  farsh: "#0b6e4f",
  colours: [
    ["imala_", { imala: "#76923c", taqlil: "#b08006" }],
    ["ibdal_", "#d62728"], ["naql", "#9467bd"], ["idgham_kabir", "#d244ac"], ["kabir_", "#d244ac"], ["idgham_", "#877d07"], ["ghunna_lam_ra", "#877d07"], ["dabt", "#877d07"],
    ["ya_idafa", "#8c564b"], ["silah_", "#008c8f"], ["ha_", "#008c8f"], ["mim_jam", "#008c8f"],
    ["hamzatayn", "#da650b"], ["hamz_", "#da650b"], ["munfasil", "#1f4e9c"], ["muttasil", "#3a7bd5"],
    ["badal", "#4a8ecc"], ["lin_hamz", "#08519c"], ["madd_arid", "#4a90a4"], ["sakt", "#555555"],
    ["iltiqa", "#aa6600"], ["tarqiq", "#8c8c8c"], ["taghliz", "#8c8c8c"],
    ["farsh_feature", { ishmam: "#b0006e", ikhtilas: "#ab3506", imala: "#76923c", taqlil: "#b08006" }],
  ],
  fallback: "#7f7f7f",
  wajhFallback: "#76923c",
  bar: { offset: 620, step: 6, inset: 5, width: 3, dash: [6, 3], labelFont: "sans-serif" },
  lineNumbers: { size: 11, colour: "#999999", x: 6 },
  overline: { y: 1200, width: 60 },
  header: { outer: 2, inner: 1, gap: 4, height: 0.8, cartouche: 0.4, nameScale: 0.78, rule: "#000000", ground: "#ffffff", panel: "#ffffff",
    shared: { cartouche: 0.46, side: 0.22, nameScale: 0.58, textScale: 0.7 } },
  ruku: { colour: "#000000", textScale: 0.45, textGap: 60, height: 1.2, frameScale: 1.9, digitScale: 1.3, insideScale: 1.1,
    stackGap: 90, sideGap: 120, insideX: 0.72, insideY: 0.6 },
};

/** The colour of a rule's (category, wajh). */
export function ruleColour(style: Style, cat: string, wajh: string): string {
  for (const [pre, c] of style.colours) {
    if (cat.startsWith(pre)) return typeof c === "string" ? c : (c[wajh] ?? style.wajhFallback);
  }
  return style.fallback;
}
