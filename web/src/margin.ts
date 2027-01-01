/** The margin (index.html `#margin`): the one place of every control. What it shows, what a press, a tap on the page,
 *  Escape and Back do to it, and where the page is cut when it opens; src/reader/sheet.ts draws it.
 *
 *  Beside the page (`COLUMN`) it is a column, always open. Under the page it is a foot line that opens upward into the
 *  tabs, over a page that keeps its size: the page is not laid out again, a part of it is shown. */

export type Tab = "reader" | "choices" | "goto" | "settings";
export const TABS: readonly Tab[] = ["reader", "choices", "goto", "settings"];
/** A screen wide enough for the column (index.html asks the same). */
export const COLUMN = "(min-width: 960.02px)";
/** A screen too low to share: under the page, a tab takes its whole height (index.html asks the same). */
export const SHORT = "(max-height: 479.98px)";

/** `tab`: the one last asked for; `open`: the tabs are up (a column always has them); `card`: a word's card is in their place. */
export interface Margin { tab: Tab; open: boolean; card: boolean }
export const AT_REST: Margin = { tab: "choices", open: false, card: false };

/** What is in the margin: a tab's pane, the word's card, or (null) the foot line alone. */
export const showing = (m: Margin, column: boolean): Tab | "card" | null => (m.card ? "card" : column || m.open ? m.tab : null);
/** A tab asked for, whatever is up. */
export const openTab = (m: Margin, tab: Tab, column: boolean): Margin => ({ tab, open: column ? m.open : true, card: false });
/** A tab pressed: the one already up shuts the margin again (under the page only). */
export const pressTab = (m: Margin, tab: Tab, column: boolean): Margin =>
  (!column && showing(m, column) === tab ? { ...m, open: false } : openTab(m, tab, column));
export const openCard = (m: Margin): Margin => ({ ...m, card: true });
/** The card shut: what was there before it. */
export const closeCard = (m: Margin): Margin => ({ ...m, card: false });
export const close = (m: Margin): Margin => ({ ...m, open: false, card: false });
/** The page a page field asks for: its number, or none where it was emptied or holds no number, so that a field cleared
 *  and left changes nothing (its number as it stands is 0, and a jump to that opens the first page). */
export const typedPage = (value: string): number | null => (value.trim() !== "" && Number.isFinite(+value) ? +value : null);
/** Escape: the card first, then the open margin. Null: there is nothing to shut. */
export const escape = (m: Margin, column: boolean): Margin | null => (m.card ? closeCard(m) : !column && m.open ? close(m) : null);
/** Whether Back has something to shut: the margin over the page's place (a column takes none of it). */
export const holdsBack = (m: Margin, column: boolean): boolean => !column && (m.open || m.card);
/** Under the page, the reader and Go to take the whole height, on a `short` screen every tab does; else the others take
 *  what they need, as the card does, up to `PART` of it. */
export const whole = (m: Margin, column: boolean, short = false): boolean => {
  const up = showing(m, column);
  return !column && up !== null && up !== "card" && (short || up === "reader" || up === "goto");
};
export const PART = 0.6;

/** The pane that holds the page's own notes (index.html `#notices`): on a phone the one open over a part of the page, so that
 *  what is left of it is not covered. Null: they are at the page's head. */
export const notesIn = (now: Tab | "card" | null, phone: boolean): Tab | null => (phone && (now === "choices" || now === "settings") ? now : null);

/** The tab an arrow moves to from `tab` (the keys already turned for a right-to-left row); null: not the row's key. */
export function tabAfter(tab: Tab, key: string): Tab | null {
  const i = TABS.indexOf(tab), n = TABS.length;
  const j = { ArrowRight: (i + 1) % n, ArrowLeft: (i + n - 1) % n, Home: 0, End: n - 1 }[key];
  return j === undefined ? null : TABS[j];
}

/** The outer share of the page on either side where a phone turns it. */
export const EDGE = 0.15;
export interface Tap {
  /** On a word; and on one that has a mark. */
  word: boolean;
  marked: boolean;
  /** How far across the reading area, 0 (left) to 1. */
  at: number;
  /** A phone, whose edges turn the page; and pages that are turned, not scrolled. */
  phone: boolean;
  turned: boolean;
  /** The margin is open over the page's place, or a card is up. */
  open: boolean;
}
export type Act = "card" | "next" | "previous" | "close" | "nothing";
/** What a tap on the page does: any word opens its card, but at a phone's edges an unmarked one turns the page; off the
 *  words it shuts what is open, else turns at the edges. The muṣḥaf turns right to left: the left edge is onward. */
export function tap({ word, marked, at, phone, turned, open }: Tap): Act {
  const edge = !phone || !turned ? null : at < EDGE ? "next" : at > 1 - EDGE ? "previous" : null;
  if (word) return edge && !marked ? edge : "card";
  return open ? "close" : edge ?? "nothing";
}

/** What takes the arrows itself: a text field, the slider, a select, the tabs, a radio group, the lists moved in by
 *  arrows. Anywhere else they turn the page, so a button left with the focus in the margin does not swallow them. */
export const OWN_ARROWS = "input:not([type=checkbox]), textarea, select, [role=tablist], [role=radiogroup], #rawi-body, #goto-juz, #goto-list, .pairs";
/** Whether ← and → turn the page with the focus on `at`; never under a pane of the whole height. */
export const arrowsTurn = (at: { closest(selector: string): unknown } | null, covered: boolean): boolean => !covered && !at?.closest(OWN_ARROWS);

/** How far the reading area (`total` tall) must scroll for the word's line to lie inside it, before the page is cut: a
 *  page can be taller than the area (a low screen, Fit width, a zoom), and `cut` shows nothing that is not in it.
 *  0 where the line is inside already. */
export function bring(ends: readonly number[], total: number, line: number | null): number {
  if (line === null || !ends.length) return 0;
  // (the first line's top: a line above its bottom)
  const from = line > 0 ? ends[line - 1] : ends.length > 1 ? ends[0] - (ends[1] - ends[0]) : Math.min(0, ends[0]);
  return (from < 0 && ends[line] - from <= total) || ends[line] > total || ends[line] <= 0 ? from : 0;
}

/** Go to's page field and slider as the page changes under them: the page read and the greatest one; the one in hand
 *  keeps what is typed. */
export function followFields(fields: readonly { value: string; max: string }[], inHand: unknown, page: string, last: number): void {
  for (const f of fields) {
    f.max = String(last);
    if (f !== inHand) f.value = page;
  }
}

/** The part of the page shown when the margin leaves `left` px of the reading area's `total`: whole lines, the word's
 *  line among them with the one after it. `ends`: each line's bottom on the drawn page, px from the area's top, rising;
 *  `line`: the word's, an index into them (null: no word, from the top). The view begins at the area's top or between two
 *  lines, and ends between two lines. */
export function cut(ends: readonly number[], total: number, left: number, line: number | null): { top: number; height: number } {
  if (left >= total) return { top: 0, height: total };   // whatever is given, the view lies within 0..total
  let top = 0;
  if (line !== null && ends.length) {
    const after = ends[Math.min(line + 1, ends.length - 1)];
    // (never past the word's own line)
    if (after > left) top = Math.min([0, ...ends].find((y) => y >= after - left) ?? 0, line > 0 ? ends[line - 1] : 0);
  }
  const bottom = [...ends, total].findLast((y) => y > top && y <= top + left);
  const height = Math.max(0, Math.min(total, bottom === undefined ? left : bottom - top));
  return { top: Math.max(0, Math.min(top, total - height)), height };
}

/** What of the reading area is left to the page over a margin that needs `need` px (the foot line's `rest` is there
 *  already): never less than the word's line whole. */
export function room(total: number, rest: number, need: number, ends: readonly number[], line: number | null): number {
  const least = line === null || !ends.length ? 0 : ends[line] - (line > 0 ? ends[line - 1] : 0);
  return Math.min(total, Math.max(least, total + rest - need));
}
/** The line the cut must move to after a choice that changed the words on `lines`: null where one of them is in the part
 *  shown (`view`, as `cut` gave it) or nothing changed here, so the page stays as it is; else the first of them. */
export function seek(lines: readonly number[], ends: readonly number[], view: { top: number; height: number }): number | null {
  const seen = (n: number) => (n > 0 ? ends[n - 1] : 0) >= view.top && ends[n] <= view.top + view.height;
  return lines.length && !lines.some(seen) ? Math.min(...lines) : null;
}
