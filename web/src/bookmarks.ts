/** The reader's bookmarks, kept on the device: each a place in one rāwī's muṣḥaf, by its first word (a page number means
 *  nothing on another layout, and a slot is the same word in all of them). No DOM; the caller reads and writes the store. */
import { compareSlots } from "./edition.ts";

export const BOOKMARK_STORE = "al-mushaf:bookmarks:v1";

export interface Bookmark {
  rawi: string;
  /** The first word of the āyah, or of the page. */
  slot: string;
  /** What was marked: an āyah, or the page that began with that word. */
  of: "ayah" | "page";
  surah: number;
  /** The āyah's number in the rāwī's own count; null where the page did not tell it. */
  ayah: number | null;
  /** When it was made, ms. */
  at: number;
}

const SLOT = /^\d+:\d+[a-h]?:\d+$/;
const valid = (b: Partial<Bookmark> | null): b is Bookmark =>
  !!b && typeof b.rawi === "string" && typeof b.slot === "string" && SLOT.test(b.slot) && (b.of === "ayah" || b.of === "page")
  && Number.isInteger(b.surah) && (b.ayah === null || Number.isInteger(b.ayah)) && Number.isFinite(b.at);

/** The stored bookmarks; what is not one is passed over. */
export function readBookmarks(raw: string | null): Bookmark[] {
  try {
    const got: unknown = JSON.parse(raw ?? "[]");
    return Array.isArray(got) ? got.filter(valid) : [];
  } catch { return []; }
}

export const sameMark = (a: Pick<Bookmark, "rawi" | "slot" | "of">, b: Pick<Bookmark, "rawi" | "slot" | "of">): boolean =>
  a.rawi === b.rawi && a.slot === b.slot && a.of === b.of;
/** With the bookmark put in, or taken out where it is there already. */
export const toggled = (all: readonly Bookmark[], b: Bookmark): Bookmark[] =>
  (all.some((x) => sameMark(x, b)) ? all.filter((x) => !sameMark(x, b)) : [...all, b]);

/** Those to list, the newest first, or in the muṣḥaf's order; `rawi`: his alone. */
export function listed(all: readonly Bookmark[], by: "newest" | "place", rawi: string | null): Bookmark[] {
  const of = all.filter((b) => rawi === null || b.rawi === rawi);
  return of.sort(by === "newest" ? (a, b) => b.at - a.at : (a, b) => compareSlots(a.slot, b.slot) || b.at - a.at);
}
