/**
 * The quarters of the ḥizb: 240, eight in a juzʾ. Where they begin is KFGQPC's Ḥafṣ print's (data/layout/signs.json, and
 * data/layout/hizb_quarters.yaml for those that begin a sūrah, which its text does not sign). The prints of Qālūn, Warsh,
 * al-Dūrī ʿan Abī ʿAmr and al-Sūsī divide the ḥizb into eighths at places of their own: for them nothing is said of quarters.
 * Built once by scripts/assets.mjs into site.json (`Quarters`); the reader asks `quarterOn`. No DOM.
 */
import { compareSlots } from "./edition.ts";
import { rawiOf } from "./ruwat.ts";

export interface Quarters {
  /** The word each quarter begins with, the first of the muṣḥaf first, and the page of the layout it is on. */
  slots: string[];
  pages: number[];
  /** The ruwāt whose print divides the ḥizb so. */
  ruwat: string[];
}
interface Signs { prints: Record<string, { hizb: string[] }>; ruwat: Record<string, { print: string }> }

/** The sūrahs of hizb_quarters.yaml with the print's page of each. */
export function parseUnsigned(yaml: string): Map<number, number> {
  const body = /^unsigned:\n((?: {2}\d+: \d+\n?)+)$/m.exec(yaml)?.[1];
  if (!body) throw new Error("hizb_quarters.yaml: no `unsigned` list");
  return new Map([...body.matchAll(/^ {2}(\d+): (\d+)$/gm)].map((m) => [+m[1], +m[2]]));
}

/** `pageOf`: the layout's page of an āyah in Ḥafṣ's numbering; `juz`: the first āyah of each juzʾ in KFGQPC's table, a check that no
 *  quarter is missing or misplaced: every eighth one begins there, or an āyah beside it (the table has juzʾ 4 at 3:92 and juzʾ 11 at
 *  9:94, the print's sign and plaque are at 3:93, p. 62, and 9:93, p. 201). Throws where they are not 240 or a juzʾ is elsewhere. */
export function buildQuarters(signs: Signs, unsigned: ReadonlyMap<number, number>, pageOf: (surah: number, ayah: number) => number | null, juz: readonly (readonly [surah: number, ayah: number])[]): Quarters {
  const hafs = signs.prints[signs.ruwat.hafs.print].hizb, own = [...hafs].sort().join();
  const slots = [...new Set([...hafs, ...[...unsigned.keys()].map((s) => `${s}:1:1`)])].sort(compareSlots);
  if (slots.length !== 240 || slots.length !== hafs.length + unsigned.size) throw new Error(`${slots.length} quarters of the ḥizb, not 240`);
  const pages = slots.map((x) => {
    const [s, a] = x.split(":").map(Number), p = pageOf(s, a);
    if (p === null) throw new Error(`the quarter at ${x} has no page`);
    return p;
  });
  if (juz.length !== 30) throw new Error(`${juz.length} juzʾ, not 30`);
  juz.forEach(([s, a], j) => {
    const [qs, qa] = slots[j * 8].split(":").map(Number);
    if (qs !== s || Math.abs(qa - a) > 1) throw new Error(`juzʾ ${j + 1} begins at ${s}:${a}, its first quarter at ${slots[j * 8]}`);
  });
  return { slots, pages, ruwat: Object.entries(signs.ruwat).filter(([, r]) => [...signs.prints[r.print].hizb].sort().join() === own).map(([id]) => id) };
}

/** A quarter: its place from 0, its juzʾ and ḥizb, and which quarter of the ḥizb it is (0: the ḥizb begins). */
export interface Quarter { i: number; juz: number; hizb: number; part: 0 | 1 | 2 | 3 }
export const quarter = (i: number): Quarter => ({ i, juz: Math.floor(i / 8) + 1, hizb: Math.floor(i / 4) + 1, part: (i % 4) as Quarter["part"] });

/** What the head of a page says: the first quarter that begins on it (`begins`), else the one it is in. Null for a rāwī whose
 *  print divides the ḥizb otherwise. */
export function quarterOn(q: Quarters | undefined, rawi: string, page: number): (Quarter & { begins: boolean }) | null {
  if (!q?.ruwat.includes(rawiOf(rawi))) return null;   // (a reading beside the twenty is numbered and marked as its rāwī's)
  const at = q.pages.indexOf(page);
  if (at >= 0) return { ...quarter(at), begins: true };
  const i = q.pages.findLastIndex((p) => p < page);
  return i < 0 ? null : { ...quarter(i), begins: false };
}

/** The first page of each juzʾ. */
export const juzStarts = (q: Pick<Quarters, "pages">): number[] => q.pages.filter((_, i) => i % 8 === 0);

/** The print's words for a quarter. */
const PART_AR = ["", "ربع ", "نصف ", "ثلاثة أرباع "] as const;
export const quarterAr = (q: Pick<Quarter, "hizb" | "part">, digits: (n: number) => string): string => `${PART_AR[q.part]}الحزب ${digits(q.hizb)}`;
