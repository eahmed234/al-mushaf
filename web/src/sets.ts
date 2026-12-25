/** Sets of choices the reader keeps under a name ("ṣilah and tawassuṭ"), for each rāwī: the options of the pages and those of
 *  the stops together. No DOM; the caller reads and writes the store and settles what a set holds (src/settle.ts). */
import { t } from "./i18n.ts";
export const SET_STORE = "al-mushaf:sets:v1";
export const NAME_MAX = 60;

export interface Chosen { choices: Record<string, string>; atStop: Record<string, string> }
export interface SavedSet extends Chosen { name: string }
export type Sets = Record<string, SavedSet[]>;

const record = (x: unknown): x is Record<string, string> =>
  !!x && typeof x === "object" && !Array.isArray(x) && Object.values(x).every((v) => typeof v === "string");

/** The stored sets; what is not one is passed over. */
export function readSets(raw: string | null): Sets {
  let got: unknown;
  try { got = JSON.parse(raw ?? "{}"); } catch { return {}; }
  if (!got || typeof got !== "object" || Array.isArray(got)) return {};
  return Object.fromEntries(Object.entries(got).map(([rawi, list]) => [rawi, (Array.isArray(list) ? list : [])
    .filter((s): s is SavedSet => !!s && typeof s.name === "string" && !!s.name && record(s.choices) && record(s.atStop))]).filter(([, l]) => l.length));
}

const flat = (r: Record<string, string>) => JSON.stringify(Object.entries(r).sort(([a], [b]) => (a < b ? -1 : 1)));
/** The same choices, in whatever order they were made. */
export const sameChosen = (a: Chosen, b: Chosen): boolean => flat(a.choices) === flat(b.choices) && flat(a.atStop) === flat(b.atStop);

/** With the set kept, last; one of that name is replaced where it stands. */
export function withSet(sets: Sets, rawi: string, set: SavedSet): Sets {
  const list = sets[rawi] ?? [], i = list.findIndex((s) => s.name === set.name);
  return { ...sets, [rawi]: i < 0 ? [...list, set] : list.map((s, k) => (k === i ? set : s)) };
}
export function withoutSet(sets: Sets, rawi: string, name: string): Sets {
  const { [rawi]: list = [], ...rest } = sets, left = list.filter((s) => s.name !== name);
  return left.length ? { ...rest, [rawi]: left } : rest;
}
/** A name to offer: the values chosen, as many as fit, and how many more. */
export function suggestedName(values: readonly string[], max = 40): string {
  let out = "";
  for (const [i, v] of values.entries()) {
    const next = out ? `${out}${t(", ")}${v}` : v, rest = values.length - i;
    if (out && next.length > max) return `${out} +${rest}`;
    out = next;
  }
  return out.slice(0, NAME_MAX);
}
