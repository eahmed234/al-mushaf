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

/** A link's choices by what the rāwī's options are (`values`: a key's wujūh, undefined for a key he has not): those
 *  that name something, and how many do not. */
export function knownChoices(choice: Record<string, string>, values: (key: string) => readonly string[] | undefined): { choice: Record<string, string>; unknown: number } {
  const got = Object.entries(choice).filter(([k, w]) => values(k)?.includes(w));
  return { choice: Object.fromEntries(got), unknown: Object.keys(choice).length - got.length };
}

/** A link's choices, read for this visit in place of the reader's own for one rāwī: his stay the stored ones until he
 *  changes a choice himself. `all`: every rāwī's choices, as they are read. */
export function lentChoices(all: Record<string, Record<string, string>>) {
  let own: { rawi: string; choices: Record<string, string> | undefined } | null = null;
  const put = (to: typeof all, { rawi, choices }: NonNullable<typeof own>) => { if (choices) to[rawi] = choices; else delete to[rawi]; };
  const back = () => { if (own) put(all, own); own = null; };
  return {
    lend(rawi: string, theirs: Record<string, string>) {
      back();
      const mine = all[rawi];
      if (flat(mine ?? {}) !== flat(theirs)) own = { rawi, choices: mine };
      all[rawi] = theirs;
    },
    /** His own again. */
    back,
    /** He changed a choice of `rawi`: what is shown is his from now. True where it was a link's till then. */
    keep(rawi: string): boolean {
      if (own?.rawi !== rawi) return false;
      own = null;
      return true;
    },
    lentFor: (rawi: string) => own?.rawi === rawi,
    /** What is to be stored. */
    stored(): typeof all {
      if (!own) return all;
      const out = { ...all };
      put(out, own);
      return out;
    },
  };
}

/** The view's three boxes as a link and the reader's own settings give them: what the link names, else what he set. */
export const shownBoxes = (link: { marks?: boolean; highlight?: boolean; ruku?: boolean }, kept: { marks?: boolean; highlight?: boolean; ruku?: boolean }) =>
  ({ marks: link.marks ?? kept.marks ?? true, highlight: link.highlight ?? kept.highlight ?? false, ruku: link.ruku ?? kept.ruku ?? false });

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
