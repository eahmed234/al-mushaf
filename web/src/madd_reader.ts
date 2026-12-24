/**
 * The madd signs in the reader (docs/render.md "The reader's shell"; ruled 2026-12-04, decisions.md "Marks, not bars"):
 * the one place that says how a page is drawn when its rāwī has madd data, so the reader (demo.ts) and the tests take
 * the same path: the madd data of the page (`MaddData.side`, src/madd_data.ts) → `maddView` (src/madd.ts) → `layoutPage`
 * with the ṭūl sign (src/madd_shapes.ts) and the madd kinds' bars off, and the squares under the lām and the rāʾ, which come with the
 * same data and the same setting.
 *
 * Whether a rāwī has madd data is the data's index, never a name here. Where there is none for the page (`unbuilt`), where
 * it could not be had (`failed`) or was made for another build of the page (`stale`), or where the reader turned the
 * setting off, the page is the view as it was and no layout option is added: the draw list is the one the page had before
 * there were any signs.
 */
import type { DrawList, PageView } from "./layout.ts";
import { SIGN_GLYPH } from "./shape.ts";
import { MADD_CATS, maddView, type MaddPlaced } from "./madd.ts";
import type { MaddData, MaddLookup } from "./madd_data.ts";
import type { Pack } from "./pack.ts";
import { publicLabel } from "./publish.ts";

/** `on`: the signs are drawn; `off`: the reader's setting is off; `none`: no madd data for this rāwī or page (a page with
 *  no pack too); `failed` / `stale`: the data was not usable (the reader says so, the page is drawn without signs). */
export type MaddState = "on" | "off" | "none" | "failed" | "stale";

export interface MaddShown {
  state: MaddState;
  /** The view to draw: `maddView`'s where the state is `on`, else the view given (the same object). */
  view: PageView;
  /** What `maddView` did with each madd rule (empty unless `on`). */
  placed: MaddPlaced[];
  /** The options to add to `layoutPage`'s: empty unless `on`. */
  layout: { maddSign?: boolean; noBars?: ReadonlySet<string>; squares?: boolean };
  /** The failure's words, where `failed`. */
  error?: string;
  /** The lengths the data gives a number for (reading name → alifs), where `on`: the key names the signs by them. */
  alifs?: Record<string, number>;
}

/** The page as the reader draws it, from the resolved `view` and what the madd data gave (`lookup` null: not asked, the
 *  setting being off or the page having no pack). */
export function maddShown(view: PageView, lookup: MaddLookup | null, on: boolean): MaddShown {
  if (!on || lookup === null) return { state: on ? "none" : "off", view, placed: [], layout: {} };
  switch (lookup.kind) {
    case "unbuilt": return { state: "none", view, placed: [], layout: {} };
    case "stale": return { state: "stale", view, placed: [], layout: {} };
    case "failed": return { state: "failed", view, placed: [], layout: {}, error: lookup.error };
    case "ok": {
      const m = maddView(view, lookup.side);
      return { state: "on", view: m.view, placed: m.placed, alifs: lookup.side.alifs, layout: { maddSign: true, noBars: MADD_CATS, squares: true } };
    }
  }
}

/** The reader's whole path for one page: the madd data of `pack` fetched (only where the setting is on), put in `view`. The
 *  fetch is part of reading the page, so a page is drawn once, with the signs or without. Never throws. */
export async function readMadd(data: MaddData, pack: Pack, view: PageView, on: boolean): Promise<MaddShown> {
  return maddShown(view, on ? await data.side(pack) : null, on);
}

/** The words that carry a bar of a madd kind in `view` (what the bars made tappable on a phone, and which the signs
 *  replace): the view's own rules, so a word `maddView` left as its text has it (no side row) is included too. */
export function maddBarSlots(view: PageView): Set<string> {
  const cats = new Map<number, string>(view.rules.map((r) => [r.id, r.cat]));
  const out = new Set<string>();
  for (const ln of view.lines) {
    if (ln.type !== "text") continue;
    for (const it of ln.items) {
      if (it.t !== "word" || !it.slot) continue;
      if ((it.bars ?? []).some((id) => MADD_CATS.has(cats.get(id) ?? ""))) out.add(it.slot);
    }
  }
  return out;
}

/** The words with a square drawn under a letter of theirs: tappable too (a rule without a bar marks nothing else). */
export function squareSlots(dl: Pick<DrawList, "glyphs">): Set<string> {
  return new Set(dl.glyphs.filter((g) => g.mark === "sound" && g.slot).map((g) => g.slot!));
}

/** The sentence for a reading whose madd data could not be used, or null (nothing is said for a rāwī or page with none).
 *  `who`: the rāwī's name. */
export function maddNotice(state: MaddState, who: string): string | null {
  if (state === "failed") return `The madd signs of ${who} could not be loaded. Check the connection and turn the page to try again. The page is shown without them.`;
  if (state === "stale") return `The madd signs on the site were made for another version of this page of ${who}, so they are not drawn. The page is shown without them.`;
  return null;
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
