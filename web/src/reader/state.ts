/** What changes as the reader is used, and more than one of its files reads or sets. */
import type { Shaper } from "../shape.ts";
import type { PauseTable, PrintSigns } from "../pausesigns.ts";
import type { SavedPlace, Script, Flow } from "../edition.ts";
import type { PageView } from "../layout.ts";
import type { Bookmark } from "../bookmarks.ts";
import type { Sets } from "../sets.ts";
import type { Place } from "../free.ts";
import type { AtStop } from "../stops.ts";
import type { PageColour, Theme } from "../theme.ts";
import * as mg from "../margin.ts";
import type { Tour } from "../tour.ts";
import type { Flash } from "../flash.ts";
import type { Zoom, Boxes, Stop, StopNote, Goal, Reading, Anchor } from "./types.ts";

interface State {
  /** `had`: the rāwīs shown last, to fall back on. `boxes`: the view's boxes as the reader set them. */
  resumed: (SavedPlace & { rawi: string; zoom?: Zoom; colour?: PageColour; down?: number; had?: string[]; boxes?: Boxes }) | null;
  /** The script drawn, and its shaper: everything on the page and every word drawn beside it. */
  script: Script;
  shaper: Shaper;
  /** The Indo-Pak pause signs while they are the ones drawn; null: the app's own (the Madinah set). */
  pauses: PauseTable | null;
  /** The 16-line print's signs, once a page has asked for them (`needPrint`). */
  print: PrintSigns | null;
  /** The line open under one options row: why a dimmed wajh is not to be had. */
  why: { rawi: string; key: string; w: number } | null;
  /** The rāwī compared beside this one (hash `cmp=`, `side=1` for Ḥafṣ), and on a phone which of the two is shown. */
  cmpRawi: string | null;
  showCmp: boolean;
  /** The first opening (src/tour.ts), while it is shown: nothing is stored, and what it changes to show its steps is put back
   *  from `tourKept` at its end. */
  tour: Tour | null;
  tourKept: { replay: boolean; rawi: string; page: number; choices?: Record<string, string>; atStop?: AtStop; cmp: string | null; free: boolean; flow: Flow; zoom: Zoom | null; marks: boolean; highlight: boolean } | null;
  /** The hash this page last wrote or applied: a popstate / hashchange to anything else is a navigation to apply. */
  stateHash: string;
  selected: string | null;
  /** The āyah the reader asked for (Go to, a search, a bookmark, a link), marked on its page until he touches the page or turns it:
   *  its words, as the page he reads has them. */
  sought: { page: number; words: (v: PageView) => string[] } | null;
  stop: Stop | null;
  /** The stops of the setting (Settings, "Stops") that Read on has joined over: on one reading, until the page is turned or read
   *  otherwise. */
  readOver: { rawi: string; page: number; slots: ReadonlySet<string> } | null;
  stopNote: StopNote | null;
  /** The control the card focuses when it is drawn again (after Stop here, a form, Read on). */
  cardFocus: string | null;
  toggleAt: number | null;
  /** What the pages read before the last choice, while the words it changed are marked (src/flash.ts). */
  flash: Flash | null;
  zoom: Zoom | null;
  theme: Theme;
  /** Null: the draw stays at the words in view. Taken by the draw that gets there. */
  goTo: Goal | null;
  /** The place left at in a reading beside the twenty while that is not open (they are off, or it did not load): kept as it was while
   *  his own is read in its place, so that it is there again when it opens (src/beside.ts `keptAs`). */
  parked: string | null;
  /** The link to a reading beside the twenty that was opened while they were off. */
  linked: string | null;
  /** The layout is changing and the next load is on its way: nothing more is written. */
  leaving: boolean;
  /** A word a choice changed out of the view, kept in it (with the page it is on); and the part of the page last shown. */
  held: { page: number; slot: string } | null;
  shownPart: { top: number; height: number; };
  /** The page as it was scrolled before the margin opened over it (src/margin.ts `unbring`). */
  brought: mg.Brought | null;
  margin: mg.Margin;
  pickMode: "read" | "compare";
  bookmarks: Bookmark[];
  current: Reading[];
  drawSeq: number;
  /** What is on screen (rāwī, page, beside): a draw that changes it is a page turn (the rise; the scroll to the top). */
  shownKey: string;
  /** The last page's drawn size, px, for the placeholder of the next. */
  lastBox: { w: number; h: number } | null;
  /** How the text is set on the screen now: "" before the first page, then the flow and whether it is free. */
  shownMode: string;
  laidArea: string;
  /** The key of the pages on screen, as they were drawn; "" where they are not one to keep (a stop asked for or read over, a failed load). */
  drawnAs: string;
  /** The line pitch the pages on screen are laid out at (font units), and the one the reading area asks for (src/setting.ts). */
  laidPitch: number;
  /** The screen of free text shown: where it begins, the word it is held by (it stays in view while the text is set another way), and the
   *  screens beside it. */
  spot: { at: Place; slot: string | null; prev: Place | null; next: Place | null } | null;
  shownTwo: boolean;
  /** The fingers on the page now. */
  fingers: number;
  /** The line the last draw was held by: the next is held by it too, while nothing has been scrolled, so that no line drifts. */
  anchor: Anchor | null;
  scrolledFrom: number;
  /** What fitPages last found: the fitted page's width, the width shown, the widest the steps go, and the default. */
  sizes: { w0: number; w: number; max: number; def: number; };
  /** What the last press put away all at once (every choice, by Reset all or by a saved set; a set removed), until another choice is
   *  made: one press brings it back. */
  undo: { rawi: string; said: string; back: () => void } | null;
  sets: Sets;
  /** The name being typed for a new set; null while none is. */
  naming: string | null;
  /** Whose word the card is of: comparing, the page it was tapped on. */
  cardRawi: string | null;
  /** What asked for the card, found again (it may have been drawn anew meanwhile); null: a tap or a press on the drawing. */
  cardBack: (() => HTMLElement | null) | null;
}

/** The reader's one set of values that change and that more than one of its files reads. (One begun `undefined!` is
 *  given its value by the file that has it, before anything reads it.) */
export const state: State = {
  resumed: null,
  script: undefined!,
  shaper: undefined!,
  pauses: undefined!,
  print: null,
  why: null,
  cmpRawi: null,
  showCmp: false,
  tour: null,
  tourKept: null,
  stateHash: "",
  selected: null,
  sought: null,
  stop: null,
  readOver: null,
  stopNote: null,
  cardFocus: null,
  toggleAt: null,
  flash: null,
  zoom: null,
  theme: "day",
  goTo: null,
  parked: undefined!,
  linked: null,
  leaving: false,
  held: null,
  brought: null,
  shownPart: undefined!,
  margin: undefined!,
  pickMode: "read",
  bookmarks: undefined!,
  current: [],
  drawSeq: 0,
  shownKey: "",
  lastBox: null,
  shownMode: "",
  laidArea: "",
  drawnAs: "",
  laidPitch: 0,
  spot: null,
  shownTwo: false,
  fingers: 0,
  anchor: null,
  scrolledFrom: 0,
  sizes: undefined!,
  undo: null,
  sets: undefined!,
  naming: null,
  cardRawi: null,
  cardBack: null,
};
