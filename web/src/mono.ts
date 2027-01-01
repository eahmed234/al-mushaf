/**
 * The page in black and white, for a screen with no colour and for a reader who does not tell the colours apart: every
 * letter, sign and bar in black on white, and a line under each letter that is coloured on paper (`Style.letterLine`), so
 * nothing on the page is said by colour alone. The signs over and under the letters are the same in every page colour.
 */
import type { LegendEntry } from "./layout.ts";
import type { Style } from "./style.ts";

const INK = "#000000";
export const PAPER_MONO = "#ffffff";
export function monoStyle(day: Style): Style {
  return {
    ...day,
    ink: INK, missing: "#767676", farsh: INK, fallback: INK, wajhFallback: INK, letterLine: true,
    colours: day.colours.map(([p, c]) => [p, typeof c === "string" ? INK : Object.fromEntries(Object.keys(c).map((k) => [k, INK]))] as const),
    lineNumbers: day.lineNumbers && { ...day.lineNumbers, colour: "#767676" },
    header: { ...day.header, rule: INK, ground: PAPER_MONO, panel: PAPER_MONO },
    ruku: { ...day.ruku, colour: INK },
  };
}

/** The Key's sample of one of the page's legend entries, as the classes of its `.sw` (index.html): the line this page draws
 *  for it, all of them black. A short line under a letter, a longer one under a word, and dashed the bar of a farsh word
 *  with no letter of its own to colour (layout/page.ts, `farsh (word)`). */
export const monoSample = (e: Pick<LegendEntry, "label" | "how">): string =>
  `bar${e.how === "letter" ? " letter" : e.label === "farsh (word)" ? " dash" : ""}`;
