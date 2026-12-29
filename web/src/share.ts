/** An āyah shared as text with a link that opens it, and a mistake reported with what is on the page. No DOM; nothing is sent
 *  from here: the reader gets a text to share, and a form on the project's page to look over and send himself. The readings'
 *  words in either are written in standard Unicode (src/standard.ts). */
import { standardText } from "./standard.ts";

/** The address links are made with: the page's own; in the app the site's (`useLinkSite`), since the app's own opens nowhere else. */
let site = "";
export const useLinkSite = (origin: string) => { site = origin.replace(/\/$/, ""); };
export const linkSite = (own: string) => site || own;

/** The link "Copy link" gives for the place shown: this page's own; in the app, the app's address on the site. */
export const placeLink = (origin: string, path: string, hash: string): string => `${linkSite(origin)}${site ? "/read/" : path}${hash}`;

/** A link to an āyah in a rāwī's muṣḥaf, by its first word: it opens on the reader's own page layout with the āyah marked. It
 *  carries no choice of the sender's, so that it changes none of the reader's. */
export const ayahLink = (origin: string, rawi: string, slot: string): string => `${linkSite(origin)}/read/#r=${encodeURIComponent(rawi)}&at=${slot}&ay=1`;
/** Whether a link marks the āyah of the word it names (`linkSlot`, src/edition.ts). */
export const marksAyah = (hash: string): boolean => /(?:^#|&)ay=1(?:&|$)/.test(hash);

export interface Shared { words: readonly string[]; sign: string | null; place: string; rawi: string; link: string }
export const shareText = (s: Shared): string => `${standardText(s.words.join(" "))}${s.sign ? ` ${s.sign}` : ""}\n${s.place} · ${s.rawi}\n${s.link}`;

export const ISSUES = "https://github.com/eahmed234/al-mushaf/issues/new";
export interface Report {
  rawi: string;
  /** "Page 42 (15 lines)", "2:255, word 3". */
  page: string;
  place: string;
  word: string;
  /** The reader's choices by name; empty: the default reading. */
  choices: readonly string[];
  /** The stop drawn on the word, if one is. */
  stop: string | null;
  /** The script and the signs shown. */
  shown: string;
  version: string;
}
// (the word, and a farsh choice's words; nothing else of it has a code point that is mapped)
export const reportBody = (r: Report): string => standardText([
  "What is wrong, and what it should be (a book and page, if you have one):", "", "", "---",
  `Rāwī: ${r.rawi}`, `Place: ${r.place} (${r.page})`, `Word: ${r.word}`,
  `Choices: ${r.choices.join("; ") || "the default reading"}`, ...(r.stop ? [`Stopped on: ${r.stop}`] : []), `Shown in: ${r.shown}`, r.version,
].join("\n"));
/** The project's form for a mistake, filled in: the reader writes what is wrong, and sends it or does not. */
export const reportUrl = (r: Report): string =>
  `${ISSUES}?${new URLSearchParams({ title: `${r.rawi}, ${r.place}`, body: reportBody(r) })}`;
