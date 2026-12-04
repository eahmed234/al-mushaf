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
    width: number;
    dash: readonly [number, number];
    labelSize: number;
    /** Label baseline below its bar, px. */
    labelDy: number;
    labelFont: string;
  };
  lineNumbers: { size: number; colour: string; x: number } | null;
  /** The sajdah line: height above the baseline and thickness, font units (DigitalKhatt's page_view.ts: 1200, 60). */
  overline: { y: number; width: number };
  /** The sūrah header's frame (px) and the name's size (× the text's). */
  header: { outer: number; inner: number; gap: number; ground: string; mark: string; nameScale: number };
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
    ["farsh_feature", { ishmam: "#b0006e", ikhtilas: "#cc5500" }],
  ],
  fallback: "#7f7f7f",
  wajhFallback: "#76923c",
  bar: { offset: 620, step: 15, width: 3, dash: [6, 3], labelSize: 9, labelDy: 11, labelFont: "sans-serif" },
  lineNumbers: { size: 11, colour: "#999999", x: 6 },
  overline: { y: 1200, width: 60 },
  header: { outer: 1.6, inner: 0.8, gap: 3.5, ground: "#f6f2e7", mark: "#ffffff", nameScale: 0.9 },
};

/** The colour of a rule's (category, wajh), as render/slice.py `colour()`. */
export function ruleColour(style: Style, cat: string, wajh: string): string {
  for (const [pre, c] of style.colours) {
    if (cat.startsWith(pre)) return typeof c === "string" ? c : (c[wajh] ?? style.wajhFallback);
  }
  return style.fallback;
}
