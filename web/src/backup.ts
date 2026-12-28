/** A copy of what the reader keeps on the device, his bookmarks and his saved sets of choices, as one file to save or send, and that
 *  file brought in on another device: added to what is there, never in place of it. No DOM. */
import { type Bookmark, readBookmarks, sameMark } from "./bookmarks.ts";
import { rawiOf } from "./ruwat.ts";
import { NAME_MAX, readSets, sameChosen, type Sets } from "./sets.ts";

const KIND = "wujuh-copy";
export interface Kept { bookmarks: readonly Bookmark[]; sets: Sets }

export const copyName = (day: Date): string => `wujuh-${day.toISOString().slice(0, 10)}.json`;
export const copyOf = (k: Kept): string => `${JSON.stringify({ kind: KIND, version: 1, bookmarks: k.bookmarks, sets: k.sets }, null, 1)}\n`;

export const countOf = (k: Kept) => ({ bookmarks: k.bookmarks.length, sets: Object.values(k.sets).reduce((n, l) => n + l.length, 0) });

/** What a copy holds; null for a file that is not one, or is of a later version than this app knows. What in it is not a bookmark or
 *  a set, or is of a rāwī who is not here, is passed over; what is of his reading by other ways than this app has is kept, for the app
 *  that has them. */
export function readCopy(text: string, ruwat: readonly string[]): Kept | null {
  let got: { kind?: unknown; version?: unknown; bookmarks?: unknown; sets?: unknown } | null;
  try { got = JSON.parse(text); } catch { return null; }
  if (!got || typeof got !== "object" || got.kind !== KIND || got.version !== 1) return null;
  const here = new Set(ruwat);
  return {
    bookmarks: readBookmarks(JSON.stringify(got.bookmarks ?? [])).filter((b) => here.has(rawiOf(b.rawi))),
    sets: Object.fromEntries(Object.entries(readSets(JSON.stringify(got.sets ?? {}))).filter(([r]) => here.has(rawiOf(r)))
      .map(([r, l]) => [r, l.map((s) => ({ name: s.name.slice(0, NAME_MAX), choices: s.choices, atStop: s.atStop }))])),
  };
}

/** What is kept with a copy added. A bookmark there already is left; so is a set of the same choices under the same name; another set of
 *  a name in use gets a number after it. */
export function withCopy(own: Kept, copy: Kept): Kept {
  const bookmarks = [...own.bookmarks];
  for (const b of copy.bookmarks) if (!bookmarks.some((x) => sameMark(x, b))) bookmarks.push(b);
  const sets: Sets = { ...own.sets };
  for (const [rawi, list] of Object.entries(copy.sets)) for (const s of list) {
    const have = sets[rawi] ?? [];
    let name = s.name, n = 2;
    for (let was; (was = have.find((x) => x.name === name)) && !sameChosen(was, s); n++) name = `${s.name.slice(0, NAME_MAX - 4)} ${n}`;
    if (!have.some((x) => x.name === name)) sets[rawi] = [...have, { ...s, name }];
  }
  return { bookmarks, sets };
}
