/** Two rules that differ on one letter: the letter has one colour, the later rule's (page.ts). Where the other is then on
 *  the page nowhere (no letter, sign or bar of its own), a short line in its colour goes under that letter; in black and
 *  white, where the letter has its line already, a second one under it. All of that drawing is here. */
import type { Shaper } from "../shape.ts";
import type { Style } from "../style.ts";
import { letterSpans } from "./over.ts";
import type { Run } from "./lines.ts";
import type { Decoration, DrawGlyph } from "./types.ts";

/** `on: false`: no such line, and a rule that shares its letters is shown by nothing (the broken input of
 *  web/test/layout.test.ts). */
export const SHARED_LINE = { on: true };

/** A rule's mark on a word as the page set it: the run, its left `x` and baseline `y` in page px, px per font unit along
 *  (`s * xs`) and down (`s`). */
export interface RuleMark {
  rule: number; cp: readonly (readonly [number, number])[]; colour: string; name: string | null;
  slot: string; run: Pick<Run, "text" | "pieces">; x: number; y: number; s: number; xs: number;
}

type Bar = Extract<Decoration, { kind: "bar" }>;

/** Adds to `decorations` the lines for the rules of `marks` that no glyph and no bar says. A word's bar that such a line
 *  would meet moves down, and the word's other bars with it. */
export function sharedLines(shaper: Pick<Shaper, "inkBounds">, marks: readonly RuleMark[], glyphs: readonly DrawGlyph[],
  decorations: Decoration[], style: Style): void {
  if (!SHARED_LINE.on || !marks.length) return;
  const said = new Set<number | undefined>([...glyphs.map((g) => g.rule), ...decorations.map((d) => (d.kind === "bar" ? d.rule : undefined))]);
  for (const m of marks) {
    if (said.has(m.rule)) continue;
    const on: boolean[] = [];
    for (const [a, b] of m.cp) for (let k = a; k < b; k++) on[k] = true;
    for (const q of letterSpans(shaper, m.run, on)) {
      const x1 = m.x + q.x0 * m.s * m.xs, x2 = m.x + q.x1 * m.s * m.xs;
      const bars = decorations.filter((d): d is Bar => d.kind === "bar" && d.slot === m.slot);
      const meets = (d: Bar) => Math.min(d.x2, x2) > Math.max(d.x1, x1);
      // under the lines the letter has already
      const y = Math.max(m.y + q.y * m.s, ...bars.filter((d) => d.label === "letter" && meets(d)).map((d) => d.y + style.bar.step));
      const words = bars.filter((d) => d.label !== "letter"), down = y + style.bar.step - Math.min(...words.filter(meets).map((d) => d.y));
      if (down > 0) for (const d of words) d.y += down;
      decorations.push({ kind: "bar", x1, x2, y, colour: style.letterLine ? style.ink : m.colour, width: style.bar.width, dash: null,
        label: "letter", second: true, slot: m.slot, rule: m.rule, ...(m.name ? { name: m.name } : {}) });
    }
  }
}
