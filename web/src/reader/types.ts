/** The shapes more than one of the reader's files handles. */
import type { Shaper } from "../shape.ts";
import type { PageView, DrawList } from "../layout.ts";
import type { Pack, Refusal } from "../pack.ts";
import type { Quarters } from "../hizb.ts";
import type { JuzQuarters } from "../juzquarters.ts";
import type { Place } from "../free.ts";
import type { MaddShown } from "../madd_reader.ts";
import type { StopOn, StopBundle, StopRow } from "../stops.ts";
import type { RawiEntry } from "../ruwat.ts";
import type { PageKey } from "../options.ts";
import type { Settled } from "../settle.ts";

export interface Site {
  /** `en`: KFGQPC's Latin name (assets.mjs; absent when its data was not on disk). */
  surahs: { n: number; name: string | null; en?: string | null; page: number }[];
  /** The juzʾ each page begins in, page 1 first (assets.mjs, from KFGQPC's Ḥafṣ data; absent without it). */
  juz?: number[];
  /** The sūrah of each page's first word, page 1 first (assets.mjs, from the page's `ref`; absent from data published before it:
   *  src/nav.ts `surahOfPage`). */
  pageSurah?: (number | null)[];
  /** The twenty ruwāt in the canonical order (assets.mjs, src/ruwat.ts: mushaf_core/ruwat.py, data/readers.yaml). */
  ruwat: RawiEntry[];
  /** Per rāwī: the āyah index of his numbering (src/nav.ts), the count's id and name; `ruling: false` for Ḥafṣ's count
   *  kept with no ruling yet (data/layout/numbering.yaml). */
  ayat: Record<string, { file: string; count: string; name: string; ruling?: false }>;
  /** The page each juzʾ starts on, and where each quarter of the ḥizb does (src/hizb.ts; with KFGQPC's data). */
  juzStart?: number[];
  hizb?: Quarters;
  /** The quarters of the juzʾ as the Indo-Pak print has them (src/juzquarters.ts). */
  juzQuarters?: JuzQuarters;
}
export type Boxes = { marks?: boolean; highlight?: boolean; ruku?: boolean };
/** The stop the reader asked for (the word card's "Stop here"): one at a time, on one reading; a page turn, another
 *  rāwī, an option or Read on ends it. `row` null: the word is read the same at a stop. src/stops.ts. */
export interface Stop extends StopOn { rawi: string; page: number; bundle: StopBundle }
/** What the last "Stop here" on a word found when it drew nothing: shown in that word's card. */
export type StopNote = { rawi: string; page: number; slot: string; kind: "loading" | "failed" | "blocked" | "refused"; keys?: string[]; of?: { bundle: StopBundle; row: StopRow } };
/** The page size (per device, kept with the reader's place, never in the hash). `null`: nothing chosen, the screen's
 *  default (fitPages: the whole page; on a screen wider than a phone where that page would be narrower than 560 px, a
 *  comfortable 680 px). `scale`: `f` times the fitted page's width. The free layout has a size of its own (`settings.text`). */
export type Zoom = { mode: "page" } | { mode: "width" } | { mode: "scale"; f: number };
/** Where the next draw goes: a page, or a word on it, or (free text turned) a line of it. `share`: how far down the view, where it scrolls, as a
 *  share of its height. `quiet`: no page turn, only another setting of the same words. */
/** (`frame`: the slot is framed for a moment as it is drawn, as a changed word is: a sūrah gone to, where it may begin far
 *  down its page.) */
export interface Goal { page: number; slot?: string; line?: number; share?: number; quiet?: boolean; frame?: boolean }

// --- the reading of the open page ----------------------------------------------------------------------

export interface Reading {
  rawi: string;
  page: number;
  pack: Pack;
  view: PageView;
  /** The page's default view. */
  base: PageView;
  /** What was set and what follows from it (src/settle.ts): the page is read with `settled.choice`. */
  settled: Settled;
  /** A page that still refuses the settled choice (it should not): it is drawn in its default reading. */
  refusal: Refusal | null;
  showing: "choice" | "default";
  dropped: { key: string; wajh: string; has: string[] }[];
  pageChoice: Record<string, string>;
  keys: PageKey[];
  dl?: DrawList;
  /** The shaper `dl` was laid out with: its glyphs are that font's. */
  shaper?: Shaper;
  /** What is drawn: `view` with the madd signs put in (src/madd_reader.ts). */
  madd: MaddShown;
  /** The page's stops, read to sign the words a stop changes (src/stopmarks.ts). */
  rows?: Readonly<Record<string, StopRow>>;
  /** Of those, the words to sign (`wordsToMark`). */
  toSign?: ReadonlySet<string>;
  /** The words the rāwī compared reads otherwise. */
  differs?: ReadonlySet<string>;
  /** Of free text (src/free.ts), whose lines can be of more than one page: the readings of those pages. This one is then what is drawn:
   *  `view` its words, `page` the page they begin on. A word's own reading is `readingOf`'s. */
  parts?: Reading[];
  /** The reading compared with it, of the same words. */
  beside?: Reading;
  /** Where a printed page begins in it: the line, from 0. */
  begins?: { line: number; page: number }[];
  /** The printed page it ends on. */
  to?: number;
  /** CSS px to a px of its draw list. */
  px?: number;
  /** The stops drawn on this reading: the setting's, and the one the reader asked for (`asked`, its word). */
  stops?: Stopped;
}
export interface Stopped {
  bundle: StopBundle | null;
  asked: string | null;
  /** The stops by their word. */
  on: ReadonlyMap<string, StopOn>;
  /** The words they redrew. */
  slots: ReadonlySet<string>;
  /** Each stopped word's text as it is read joined. */
  joined: ReadonlyMap<string, string | undefined>;
  /** A stop is drawn on the word before the page. */
  begun: boolean;
  /** Of the setting's stops, those an option of the reader's changes, by word: they are not drawn. */
  left: ReadonlyMap<string, string[]>;
  /** The setting's stops could not be had: the page is read joined. */
  none?: true;
}

// --- pages drawn ahead, and the turn ----------------------------------------------------------------------------------

/** A page read and laid out before it is turned to; `secs` its elements, built when first wanted and used once. */
export interface Spread {
  rs: Reading[]; secs: Section[] | null; pitch: number;
  /** Of free text: where the screen begins, and the screens beside it. */
  at?: Place; prev?: Place | null; next?: Place | null;
}
/** One page's element: its heading, running head, drawing and folio. The text layer is put in when it is shown. */
export interface Section { el: HTMLElement; surface: HTMLElement; r: Reading }

/** A line in view: the word it begins with, the page that is on, and its top, px under the view's. */
export interface Anchor { page: number; slot: string; down: number }
