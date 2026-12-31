/**
 * The other script and the other layouts: the assertions of `views` on each other pair of a page layout and a script
 * (indopak.ts, lines.ts, lines_indopak.ts, pauses.ts, pauses_indopak.ts here). The IndoPak words of all the twenty are checked
 * in the first layout, with the script's own checks (indopak_checks.ts). The others have the same words, so what is new in them
 * is their lines, and most of those are the same in every rāwī: every page of Ḥafṣ and, of the other nineteen, each page in a fifth
 * of them, a different fifth from page to page. The Indo-Pak pause signs (pause_checks.ts) are one table for the twenty:
 * checked on the same share of the pages, in the pair with the least room for them and in the print's own.
 *
 * A page is made into the view drawn as the reader makes it (src/dress.ts). In the IndoPak script that takes the words beside
 * the page, from its pack, and the page is drawn with its madd signs, as it is always read. With them every maddah is written
 * short (the sign says the length), so what holds the spelling to the Indo-Pak text takes it without them (`spelt`).
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { dress, layoutOptions, withMadd, type Dressing } from "../../src/dress.ts";
import { LINE_PITCH, textWidthOf } from "../../src/justify.ts";
import type { DrawList, FitLine, PageView } from "../../src/layout.ts";
import { table as print } from "../../src/pause_print16.ts";
import type { PauseTable } from "../../src/pausesigns.ts";
import { readerGeometry } from "../../src/setting.ts";
import type { Shaper } from "../../src/shape.ts";
import { REPO, VIEW_HOW } from "../../scripts/node.ts";
import { PAGES } from "../../scripts/page_layouts.ts";
import { memoFit, type ViewCtx } from "../fits.ts";
import { maddSide } from "../madd_built.ts";
import { loadPack } from "../packs.ts";
import { checkView, layoutUnmarked } from "../view_checks.ts";
import { beside, byPage, pageOf, stems, viewsDir } from "./drawing.ts";
import { sha256, type Part, type Unit } from "./unit.ts";

/** Whether a line of the page ends on a word with both a sakt read with it and a pause sign. */
export const saktMeetsPause = (v: PageView): boolean => {
  const sakt = new Set(v.rules.flatMap((r) => (r.wajh === "sakt" ? [r.slot] : [])));
  return v.lines.some((l) => {
    if (l.type !== "text") return false;
    const last = l.items.findLast((i) => i.t === "word");
    return last?.t === "word" && last.pause !== undefined && sakt.has(last.slot);
  });
};

/** What a pair has of its own. */
export interface Pair {
  layout: keyof typeof PAGES;
  /** its font, loaded once a thread */
  shaper(): Promise<Shaper>;
  /** the script drawn; default the Madinah one */
  script?: "indopak";
  /** the Indo-Pak pause signs' table in place of the text's: checked on a share of the pages in every layout */
  pauses?: PauseTable;
  /** a check of its own on each page: the engine's view, and the view as drawn (`unmarked`: view_checks.ts `layoutUnmarked`;
   *  `spelt`: dressed with no madd signs) */
  also?: { name: string; check(c: ViewCtx, engine: PageView, drawn: PageView, fit: FitLine, unmarked: () => DrawList, spelt: () => PageView): unknown };
  /** the other files it reads */
  files?: string[];
}

export function pairUnit(id: string, { layout, shaper: load, script, pauses, also, files = [] }: Pair): Unit {
  const dir = () => (layout === "madinah15" ? viewsDir() : join(REPO, `build/${layout}/page/${layout}`));
  let c: ViewCtx, last: { page: string; fit: FitLine } | undefined;
  // the reader's settings on this pair (on the 16 lines the app's own pause signs are that print's: its IndoPak pages)
  const settings: Dressing = { layout, script: script ?? "madinah", pauses: pauses ?? null, print: script ? print : null };
  return {
    id,
    files,
    items() {
      const all = byPage(stems(dir(), VIEW_HOW));
      if (layout === "madinah15" && !pauses) return all;
      const ruwat = [...new Set(all.map((x) => x.slice(0, -5)))].filter((r) => !beside(r));
      // (a fifth of each rāwī's pages, and of each reading beside the twenty's; and, without a pause table, every page of Khalaf's
      // where a line ends on a word with a sakt and a pause sign, the sign clear of the sīn: view_checks.ts `line_end`)
      return all.filter((x) => x.startsWith("hafs_") || (Math.max(0, ruwat.indexOf(x.slice(0, -5))) + +pageOf(x)) % 5 === 0
        || (!pauses && x.startsWith("khalaf_an_hamzah_") && saktMeetsPause(JSON.parse(readFileSync(join(dir(), `${x}.json`), "utf8")))));
    },
    chunk: 20,
    weight: 4,
    group: pageOf,
    async init() {
      if (c) return;
      const shaper = await load();
      c = { shaper, geom: { ...readerGeometry(shaper.upem, textWidthOf(layout), LINE_PITCH), rows: PAGES[layout].rows }, fontSha: shaper.config.sha256! };
    },
    prepare(item) {
      const bytes = readFileSync(join(dir(), `${item}.json`)), rawi = item.slice(0, -5), page = +pageOf(item);
      // (read for the IndoPak script alone: a Madinah page is its view and nothing else)
      const pack = script ? loadPack(rawi, page, layout) : {}, side = script ? maddSide(rawi, page, layout) : null;
      const key = script ? sha256(bytes, JSON.stringify([(pack as { before?: string }).before, (pack as { after?: string }).after, side])) : sha256(bytes);
      if (last?.page !== pageOf(item)) last = { page: pageOf(item), fit: memoFit() };
      const { fit } = last;
      let view: PageView | undefined, made: { view: PageView; ctx: ViewCtx } | undefined, plain: DrawList | undefined;
      const engine = () => (view ??= JSON.parse(bytes.toString("utf8")) as PageView);
      const read = () => (made ??= (() => {
        const madd = side ? withMadd(engine(), side) : null;
        const drawn = dress(madd ? { pack, madd } : { pack, view: engine() }, settings);
        return { view: drawn, ctx: madd ? { ...c, options: layoutOptions(madd, settings) } : c };
      })());
      const spelt = () => dress({ pack, view: engine() }, settings);
      const unmarked = () => (plain ??= layoutUnmarked(read().ctx, read().view, fit));
      const parts: Part[] = [{ name: "views", key, run: () => checkView(read().ctx, read().view, fit, unmarked) }];
      if (also) parts.push({ name: also.name, key, run: () => also.check(read().ctx, engine(), read().view, fit, unmarked, spelt) });
      return { parts };
    },
  };
}
