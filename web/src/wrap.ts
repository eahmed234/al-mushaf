/**
 * Large text: a page's words set in lines of the screen's width, more of them than the print's. The lines are the print's no
 * longer (its pages still are), so nothing is cut at the sides and nothing is panned: the page scrolls down.
 *
 * `wrapView` breaks the page's running text again, at the width given, where the lines come out most even; the sūrah headers
 * and the basmalahs keep their own lines, and a basmalah the print has in the header gets one. It is a view like any other after that, set by the same layout.
 */
import { lineRuns, naturalWidth, type Geometry, type Item, type PageView, type Run, type ViewLine } from "./layout.ts";
import { madinaGeometry } from "./justify.ts";
import { MARGIN_PX, PAGE_BOTTOM, PAGE_PX, PAGE_TOP } from "./setting.ts";
import type { Shaper } from "./shape.ts";

/** How much larger than on a page as wide as the screen the letters are, step by step. */
export const WRAP_STEPS: readonly number[] = [1.25, 1.5, 1.75, 2, 2.5, 3];
export const isWrap = (f: unknown): f is number => typeof f === "number" && WRAP_STEPS.includes(f);

/** The line pitch of large text, font units: a little more than the print's, whose lines are packed for the page. */
export const WRAP_PITCH = 2100;

/** The page's geometry with letters `f` times as large as a page of `textWidth` has them. As many lines as there are. */
export function wrapGeometry(upem: number, textWidth: number, f: number): Geometry {
  const g = madinaGeometry(PAGE_PX, upem, textWidth / f, WRAP_PITCH), u = g.fontSize / upem;
  return { ...g, marginLeft: MARGIN_PX, marginRight: MARGIN_PX, top: PAGE_TOP * u, bottom: PAGE_BOTTOM * u };
}

/** A last line shorter than this share of the width stands in the middle at its own width, as the print sets one. */
const LAST = 0.9;

/** Whether two runs stay on one line: an āyah's end with its last word, a ḥizb sign with the word it stands before. */
const held = (a: Run, b: Run) => b.kind === "ayah" || a.kind === "hizb";

/** Where each line starts (an index into the runs), for lines of at most `target`: with the least unevenness, the squares of the
 *  white left on each line but the last. Words held together that are wider than a line have one of their own. */
export function breaks(runs: readonly Run[], space: number, target: number): number[] {
  const may = runs.map((_, k) => k).filter((k) => k === 0 || !held(runs[k - 1], runs[k]));   // where a line may start
  const n = may.length, cost = new Array<number>(n + 1).fill(Infinity), from = new Array<number>(n + 1).fill(0);
  cost[0] = 0;
  for (let i = 0; i < n; i++) for (let j = i + 1; j <= n; j++) {
    const w = naturalWidth(runs.slice(may[i], may[j] ?? runs.length), space);
    if (w > target && j > i + 1) break;
    const white = j === n ? 0 : Math.max(0, 1 - w / target), c = cost[i] + white * white;
    if (c < cost[j]) { cost[j] = c; from[j] = i; }
  }
  const out: number[] = [];
  for (let j = n; j > 0; j = from[j]) out.unshift(may[from[j]]);
  return out;
}

/** The page with its running text in lines of at most `target` font units. */
export function wrapView(shaper: Shaper, view: PageView, target: number): PageView {
  const space = shaper.shapeWord(" ").advance, lines: ViewLine[] = [];
  let items: Item[] = [];
  const flush = () => {
    if (!items.length) return;
    const runs = lineRuns(shaper, { n: 0, type: "text", items });
    // an item with nothing to draw (a word this reading has not) goes with the one after it
    const at = runs.map((r) => items.indexOf(r.source ?? r.item));
    const starts = breaks(runs, space, target);
    starts.forEach((a, k) => {
      const b = starts[k + 1] ?? runs.length, last = b === runs.length;
      const w = naturalWidth(runs.slice(a, b), space) / target;
      lines.push({ n: lines.length + 1, type: "text", ...(last && w < LAST ? { width: Math.min(1, w * 1.02) } : {}),
        items: items.slice(k ? at[a - 1] + 1 : 0, last ? items.length : at[b - 1] + 1) });
    });
    items = [];
  };
  for (const l of view.lines) {
    if (l.type === "text") { items.push(...l.items); continue; }
    flush();
    if (l.type === "surah_header" && l.text !== undefined) {
      const { text, ...head } = l;
      lines.push({ ...head, n: lines.length + 1 }, { n: lines.length + 2, type: "basmalah", surah: l.surah, text });
      continue;
    }
    lines.push({ ...l, n: lines.length + 1 });
  }
  flush();
  return { ...view, lines };
}
