/**
 * The look: colours and mark geometry, passed to layout as data. The colour table is render/slice.py's provisional
 * COLOURS (one per feature family, matched by category prefix; #76923c is the decided imālah green). Nothing here
 * is a qirāʾāt rule: it maps a rule's (cat, wajh) label from the page view to a colour.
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
  lineNumbers: { size: number; colour: string; x: number } | null;
  /** The sajdah line: height above the baseline and thickness, font units (DigitalKhatt's page_view.ts: 1200, 60). */
  overline: { y: number; width: number };
  /** The sūrah header's frame (px) and the name's size (× the text's). */
  header: { outer: number; inner: number; gap: number; ground: string; mark: string; nameScale: number };
  /** The rukūʿ marks: the small ع in the text (× the text's size; its gap above the run's ink, font units), the margin
   *  stack (its height as a fraction of the line box; digit sizes and gaps relative to the ع, font units; where the
   *  āyāt count sits in the ع's ink box: `insideX` from its left, `insideY` down from its top, fractions).
   *  `frameScale` is the top and bottom numbers' size the stack is fitted to its line box and column with (so the ع
   *  and the āyāt count keep their size); `digitScale` is the size they are drawn at (2026-12-05, feedback: "just make the
   *  top and bottom numbers smaller": 1.9 → 1.3; 1.9, equal to `frameScale`, draws them as before). */
  ruku: { colour: string; textScale: number; textGap: number; height: number; frameScale: number; digitScale: number;
    insideScale: number; stackGap: number; sideGap: number; insideX: number; insideY: number };
}

export const SLICE_STYLE: Style = {
  ink: "#000000",
  missing: "#aaaaaa",
  farsh: "#0b6e4f",
  colours: [
    ["imala_", { imala: "#76923c", taqlil: "#c58b00" }],
    ["ibdal_", "#d62728"], ["naql", "#9467bd"], ["idgham_kabir", "#e377c2"], ["idgham_", "#bcbd22"],
    ["ya_idafa", "#8c564b"], ["silah_", "#17becf"], ["ha_", "#17becf"], ["mim_jam", "#17becf"],
    ["hamzatayn", "#ff7f0e"], ["hamz_", "#ff7f0e"], ["munfasil", "#1f4e9c"], ["muttasil", "#3a7bd5"],
    ["badal", "#6baed6"], ["lin_hamz", "#08519c"], ["madd_arid", "#4a90a4"], ["sakt", "#555555"],
    ["iltiqa", "#aa6600"], ["tarqiq", "#999999"], ["taghliz", "#999999"],
    ["farsh_feature", { ishmam: "#b0006e", ikhtilas: "#cc5500", imala: "#76923c", taqlil: "#c58b00" }],
  ],
  fallback: "#7f7f7f",
  wajhFallback: "#76923c",
  bar: { offset: 620, step: 6, inset: 5, width: 3, dash: [6, 3], labelFont: "sans-serif" },
  lineNumbers: { size: 11, colour: "#999999", x: 6 },
  overline: { y: 1200, width: 60 },
  header: { outer: 1.6, inner: 0.8, gap: 3.5, ground: "#f6f2e7", mark: "#ffffff", nameScale: 0.9 },
  ruku: { colour: "#000000", textScale: 0.45, textGap: 60, height: 0.9, frameScale: 1.9, digitScale: 1.3, insideScale: 1.1,
    stackGap: 90, sideGap: 120, insideX: 0.72, insideY: 0.6 },
};

/** The colour of a rule's (category, wajh), as render/slice.py `colour()`. */
export function ruleColour(style: Style, cat: string, wajh: string): string {
  for (const [pre, c] of style.colours) {
    if (cat.startsWith(pre)) return typeof c === "string" ? c : (c[wajh] ?? style.wajhFallback);
  }
  return style.fallback;
}
