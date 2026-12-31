/** The unit `sajdahs`: sajdahs.test.ts, every page with a sajdah of any count, for every rāwī on every layout. */
import { readFileSync } from "node:fs";
import { checkSajdahPage, LAYOUTS as SAJDAH_LAYOUTS, SAJDAH_DATA, sajdahPages, sajdahRuwat, SIGNS_DATA, viewFile, type LayoutId } from "../sajdah_checks.ts";
import { besideOf } from "../dressed.ts";
import { ctx, fitsOf, indopak, initBoth, viewsDir } from "./drawing.ts";
import { one, sha256, type Unit } from "./unit.ts";

export const sajdahs: Unit = {
  id: "sajdahs",
  files: [SAJDAH_DATA, SIGNS_DATA],
  items: () => SAJDAH_LAYOUTS.flatMap(([id, dir, first, last]) => {
    const pages = sajdahPages(id === "madinah15" ? viewsDir() : dir, first, last);
    return pages.flatMap((p) => sajdahRuwat().map((rawi) => `${id}|${rawi}|${p}`));
  }),
  chunk: 20,
  weight: 5,
  group: (item) => { const [id, , page] = item.split("|"); return `${id} ${page}`; },
  init: initBoth,
  prepare(item) {
    const [id, rawi, page] = item.split("|") as [LayoutId, string, string];
    const dir = id === "madinah15" ? viewsDir() : SAJDAH_LAYOUTS.find((l) => l[0] === id)![1];
    const bytes = readFileSync(viewFile(dir, rawi, +page));
    const fit = (other: boolean) => fitsOf(`${other ? "indopak" : "madinah"} sajdah ${id} ${page}`);
    return one(sha256(bytes, JSON.stringify(besideOf({ rawi, page: +page }, id))), () => checkSajdahPage({ madinah: ctx().shaper, indopak: indopak(), fit }, JSON.parse(bytes.toString("utf8")), id, rawi));
  },
};
