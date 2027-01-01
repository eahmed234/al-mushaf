/**
 * The madd signs in the reader (docs/render.md "The reader's shell"; ruled 2026-12-04, decisions.md "Marks, not bars"):
 * the one place that says how a page is drawn when its rāwī has madd data, so the reader (reader.ts) and the tests take
 * the same path: where the page's madd signs sit (`MaddSide`, which comes with the page: src/readings.ts) → `maddView` (src/madd.ts) → `layoutPage`
 * with the ṭūl sign (src/madd_shapes.ts) and the madd kinds' bars off, and the squares under the lām and the rāʾ, which come with the
 * same data. No setting turns them off (the maintainer, 2026-12-24).
 */
import type { DrawList, PageView } from "./layout.ts";
import { SIGN_GLYPH } from "./shape.ts";
import { MADD_CATS, maddView, type MaddPlaced, type MaddSide } from "./madd.ts";
import { publicLabel } from "./publish.ts";

export interface MaddShown {
  /** The view to draw. */
  view: PageView;
  /** What `maddView` did with each madd rule. */
  placed: MaddPlaced[];
  /** The options to add to `layoutPage`'s. */
  layout: { maddSign: boolean; noBars: ReadonlySet<string>; squares: boolean };
  /** The lengths the data gives a number for (reading name → alifs): the key names the signs by them. */
  alifs: Record<string, number>;
}

/** The page as the reader draws it, from the resolved `view`, where its signs sit, and the words it draws stopped on. */
export function maddShown(view: PageView, side: MaddSide, stopped?: ReadonlySet<string>): MaddShown {
  const m = maddView(view, side, stopped);
  return { view: m.view, placed: m.placed, alifs: side.alifs, layout: { maddSign: true, noBars: MADD_CATS, squares: true } };
}

/** What the key says of each sign, by the number of alifs: 1 no maddah, 2 the ordinary maddah, 3 the ṭūl sign (decisions.md,
 *  "Marks, not bars"). */
export const KEY_SIGNS: readonly { alifs: 1 | 2 | 3; how: string }[] = [
  { alifs: 1, how: "no maddah" }, { alifs: 2, how: "the ordinary maddah" }, { alifs: 3, how: "a sign of its own" },
];

/** What the key says of each square, by its glyph: shown for those the page has (decisions.md, "Squares for the lām and the
 *  rāʾ"). */
export const KEY_SQUARES: readonly { glyph: number; how: string }[] = [
  { glyph: SIGN_GLYPH.squareFull, how: "full square: taghlīẓ, a heavy lām" },
  { glyph: SIGN_GLYPH.square, how: "empty square: tarqīq, a light rāʾ" },
];

/** The length's name for each of 1, 2 and 3 alifs, in the words of the catalogue (a key whose labels name them all, first one that
 *  gives each its number; the label cut at its gloss, "ṭūl, 3 alifs"): `alifs` is the data's (reading name → number). A length
 *  the catalogue does not name is missing from the result. */
export function lengthNames(keys: readonly { labels?: Record<string, { ar?: string; en?: string }> }[], alifs: Record<string, number>): Map<number, string> {
  const wajhOf = (n: number, labels: Record<string, unknown>) => Object.keys(alifs).find((w) => alifs[w] === n && Object.hasOwn(labels, w));
  const all = keys.filter((x) => x.labels && [1, 2, 3].every((n) => wajhOf(n, x.labels!) !== undefined));
  const k = all.find((x) => [1, 2, 3].every((n) => x.labels![wajhOf(n, x.labels!)!].en?.includes(String(n)))) ?? all[0];
  const out = new Map<number, string>();
  if (!k?.labels) return out;
  for (const n of [1, 2, 3]) {
    const l = k.labels[wajhOf(n, k.labels)!];
    const t = publicLabel(l.en ?? l.ar);
    if (t) out.set(n, t);
  }
  return out;
}
