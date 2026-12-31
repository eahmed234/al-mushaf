/**
 * The other script and the other layouts: the assertions of `views` on each other pair of a page layout and a script
 * (indopak.ts, lines.ts, lines_indopak.ts, pauses.ts, pauses_indopak.ts here). The IndoPak words of all the twenty are checked
 * in the first layout, with the script's own checks (indopak_checks.ts). The others have the same words, so what is new in them
 * is their lines, and most of those are the same in every rāwī: every page of Ḥafṣ and, of the other nineteen, each page in a fifth
 * of them, a different fifth from page to page. The Indo-Pak pause signs (pause_checks.ts) are one table for the twenty:
 * checked on the same share of the pages, in the pair with the least room for them and in the print's own.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { LINE_PITCH, textWidthOf } from "../../src/justify.ts";
import type { DrawList, FitLine, PageView } from "../../src/layout.ts";
import { readerGeometry } from "../../src/setting.ts";
import type { Shaper } from "../../src/shape.ts";
import { REPO, VIEW_HOW } from "../../scripts/node.ts";
import { PAGES } from "../../scripts/page_layouts.ts";
import { memoFit, type ViewCtx } from "../fits.ts";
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
  /** the view as the script writes it */
  written?(v: PageView): PageView;
  /** the view with a table of pause signs: checked on a share of the pages in every layout */
  signed?(v: PageView): PageView;
  /** a check of its own on each page: the engine's view, and the view as drawn (`unmarked`: view_checks.ts `layoutUnmarked`) */
  also?: { name: string; check(c: ViewCtx, engine: PageView, drawn: PageView, fit: FitLine, unmarked: () => DrawList): unknown };
  /** the other files it reads */
  files?: string[];
}

export function pairUnit(id: string, { layout, shaper: load, written = (v) => v, signed, also, files = [] }: Pair): Unit {
  const dir = () => (layout === "madinah15" ? viewsDir() : join(REPO, `build/${layout}/page/${layout}`));
  let c: ViewCtx, last: { page: string; fit: FitLine } | undefined;
  return {
    id,
    files,
    items() {
      const all = byPage(stems(dir(), VIEW_HOW));
      if (layout === "madinah15" && !signed) return all;
      const ruwat = [...new Set(all.map((x) => x.slice(0, -5)))].filter((r) => !beside(r));
      // (a fifth of each rāwī's pages, and of each reading beside the twenty's; and, without a pause table, every page of Khalaf's
      // where a line ends on a word with a sakt and a pause sign, the sign clear of the sīn: view_checks.ts `line_end`)
      return all.filter((x) => x.startsWith("hafs_") || (Math.max(0, ruwat.indexOf(x.slice(0, -5))) + +pageOf(x)) % 5 === 0
        || (!signed && x.startsWith("khalaf_an_hamzah_") && saktMeetsPause(JSON.parse(readFileSync(join(dir(), `${x}.json`), "utf8")))));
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
      const bytes = readFileSync(join(dir(), `${item}.json`)), key = sha256(bytes);
      if (last?.page !== pageOf(item)) last = { page: pageOf(item), fit: memoFit() };
      const { fit } = last;
      let view: PageView | undefined, spelt: PageView | undefined, plain: DrawList | undefined;
      const engine = () => (view ??= JSON.parse(bytes.toString("utf8")) as PageView);
      const drawn = () => (spelt ??= written(signed ? signed(engine()) : engine()));
      const unmarked = () => (plain ??= layoutUnmarked(c, drawn(), fit));
      const parts: Part[] = [{ name: "views", key, run: () => checkView(c, drawn(), fit, unmarked) }];
      if (also) parts.push({ name: also.name, key, run: () => also.check(c, engine(), drawn(), fit, unmarked) });
      return { parts };
    },
  };
}
