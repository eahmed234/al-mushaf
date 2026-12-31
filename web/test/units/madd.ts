/** The units `madd` and `madd_lengths`: madd_collisions.test.ts and madd_lengths.test.ts, the madd signs against other ink. */
import { readFileSync } from "node:fs";
import { bundleOf } from "../../src/pack.ts";
import { allRuwat, lengthChoices, measureKinds, mergeKinds, pagesOf, unitsOf, type ByKind, type Signs, type What } from "../../scripts/madd_collisions.ts";
import { builtFiles, builtMadd } from "../madd_built.ts";
import { beside, fitsOf } from "./drawing.ts";
import { one, sha256, type Unit } from "./unit.ts";

// --- madd: madd_collisions.test.ts -------------------------------------------------------------------------------------------

/** The līn words read with ṭūl: allowed only with the badal's ṭūl (dabba 201-202), its own option at 10:51:7 too. */
const LIN_TUL = { badal: "tul", "badal@10:51:7": "tul", lin_hamz: "tul" };
const INDOPAK13 = { layout: "indopak13", script: "indopak", pauses: "indopak" } as const, INDOPAK16 = { ...INDOPAK13, layout: "indopak16" } as const, INDOPAK15 = { ...INDOPAK13, layout: "indopak15" } as const;
/** The nineteen of the twenty beside Warsh: a sweep over them gives each its own nineteenth of the pages, so every page is
 *  drawn once. */
export const others = (): string[] => allRuwat().filter((r) => r !== "warsh" && !beside(r));
/** What is measured over all the pages of a layout: whose, which signs, with which choice and settings. */
/** `lengths`: in place of the default reading, every length choice of each rāwī (`lengthChoices`), the pages each changes;
 *  "all": every rāwī with madd data. */
interface Sweep { ruwat: "warsh" | "khallad" | "others" | "all"; kinds: Signs[]; what: What; lengths?: true }
export const SWEEPS = {
  warsh: { ruwat: "warsh", kinds: ["tul", "tawassut", "lin", "squares"], what: {} },
  warsh_lin_tul: { ruwat: "warsh", kinds: ["lin"], what: { choice: LIN_TUL } },
  warsh_indopak: { ruwat: "warsh", kinds: ["tul", "squares"], what: { script: "indopak" } },
  khallad: { ruwat: "khallad", kinds: ["tul"], what: {} },
  others: { ruwat: "others", kinds: ["tul", "tawassut"], what: {} },
  others13_indopak: { ruwat: "others", kinds: ["tul", "tawassut"], what: INDOPAK13 },
  others16_indopak: { ruwat: "others", kinds: ["tul", "tawassut"], what: INDOPAK16 },
  others15_indopak: { ruwat: "others", kinds: ["tul", "tawassut"], what: INDOPAK15 },
} satisfies Record<string, Sweep>;
// --- madd_lengths: madd_lengths.test.ts --------------------------------------------------------------------------------
/** Every length a rāwī can choose for each graded madd kind (the sweeps above read the defaults, and Warsh's badal is qaṣr
 *  by default); and on a print's pages in the IndoPak script, where a sign can meet the line above. A unit of their own, so
 *  that CI's parts stay even. */
export const LENGTH_SWEEPS = {
  lengths: { ruwat: "all", kinds: ["tul", "tawassut"], what: {}, lengths: true },
  lengths15_indopak: { ruwat: "warsh", kinds: ["tul", "tawassut"], what: INDOPAK15, lengths: true },
  khallad16_indopak: { ruwat: "khallad", kinds: ["tul"], what: INDOPAK16 },
} satisfies Record<string, Sweep>;
const sweep = (name: string) => ({ ...SWEEPS, ...LENGTH_SWEEPS })[name as keyof typeof SWEEPS | keyof typeof LENGTH_SWEEPS] as Sweep;
/** What the pages of an item are drawn in, and their bundle of eight: items alike in both draw the same pages under other
 *  choices, and share their fits (`fitsOf`). */
const drawnIn = (item: string) => { const [name, , pages] = item.split("|"), { what } = sweep(name); return `${what.script ?? "madinah"} ${what.layout ?? "madinah15"} ${bundleOf(+pages.split(",")[0])}`; };
const maddUnit = (id: string, sweeps: Record<string, Sweep>): Unit => ({
  id,
  files: [],
  items() {
    if (!builtMadd()) return [];
    // (by the pages drawn: `group`)
    const at = (item: string) => `${drawnIn(item)} ${item.split("|")[2].split(",")[0].padStart(3, "0")}`;
    return Object.entries(sweeps).flatMap(([name, { ruwat, what, lengths }]) => {
      const layout = what.layout ?? "madinah15", rest = others();
      if (!builtMadd("hafs", layout)) return [];
      if (lengths) return (ruwat === "all" ? allRuwat() : [ruwat]).flatMap((rawi) => lengthChoices(rawi, layout).flatMap((l) =>
        unitsOf(rawi, l.pages).map((u) => `${name}|${rawi}|${u.pages.join(",")}|${l.name}`)));
      const units = ruwat === "others" ? unitsOf(rest, (r) => pagesOf(layout, rest.length, rest.indexOf(r))) : unitsOf(ruwat, pagesOf(layout));
      return units.map((u) => `${name}|${u.rawi}|${u.pages.join(",")}`);
    }).map((item) => [at(item), item] as const).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)).map(([, item]) => item);
  },
  chunk: 8,
  weight: 6,
  group: drawnIn,
  prepare(id) {
    const [name, rawi, list, length] = id.split("|"), pages = list.split(",").map(Number);
    const { kinds, what: own } = sweep(name);
    const what = length ? { ...own, choice: lengthChoices(rawi, own.layout).find((l) => l.name === length)!.choice } : own;
    const fitFor = (page: number) => fitsOf(`${what.script ?? "madinah"} ${what.layout ?? "madinah15"} ${page}`);
    return one(sha256(id, JSON.stringify(what), ...builtFiles(rawi, bundleOf(pages[0]), what.layout).map((f) => readFileSync(f))), () => measureKinds(rawi, pages, kinds, undefined, { ...what, fitFor }));
  },
});
export const madd = maddUnit("madd", SWEEPS), madd_lengths = maddUnit("madd_lengths", LENGTH_SWEEPS);
/** What a sweep of the unit `madd` or `madd_lengths` found over all its pages. */
export const sweepOf = (contrib: Record<string, ByKind>, name: keyof typeof SWEEPS | keyof typeof LENGTH_SWEEPS): ByKind =>
  mergeKinds(Object.entries(contrib).flatMap(([id, c]) => (id.startsWith(`${name}|`) ? [c] : [])), sweep(name).kinds);
