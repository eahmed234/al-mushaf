/** The first opening (docs/render.md "The first opening"): four things done by hand over a real page, then the reader's
 *  own page. Here are its states and what its third step says; what it shows is src/tour_view.ts, and src/reader/tour.ts moves it. */
import type { SlimCatalogue } from "./publish.ts";
import { offer, open, press, settle } from "./settle.ts";

/** Steps 2 to 4 are over the page that holds this word, read by this rāwī; step 2 shows its ruling of two hamzahs in one
 *  word (test/tour.test.ts holds the page's data to both). */
export const TOUR_RAWI = "warsh", TOUR_WORD = "2:6:6", TOUR_RULE = "hamzatayn";
/** The rāwī he is offered first, and the one set beside the tour's. */
export const TOUR_FIRST = "hafs";
/** Step 3's two choices, in the order shown; the second follows the first. */
export const TOUR_KEYS = ["imala_ya", "badal"] as const;
export type TourKey = (typeof TOUR_KEYS)[number];

/** "answer": step 2's word has been tapped. "done": the last screen. */
export type Step = "reader" | "word" | "answer" | "choice" | "two" | "done";
export const STEPS: readonly Step[] = ["reader", "word", "answer", "choice", "two", "done"];
/** The "{n} of 4" of a step (the last screen has none). */
export const stepNumber = (at: Step): number => ({ reader: 1, word: 2, answer: 2, choice: 3, two: 4, done: 0 })[at];

export interface Tour {
  at: Step;
  /** The reader chosen in step 1: whose page opens at the end. */
  rawi: string;
  /** Step 3: something has been pressed, so Next is there. */
  pressed: boolean;
  /** Step 4: the page shows the other of the two. */
  other: boolean;
}
export const startTour = (rawi: string): Tour => ({ at: "reader", rawi, pressed: false, other: false });

export type Move = "next" | "word" | "back";
/** `tour` after a move. A move a step does not have leaves it (the word answers in step 2 only, Next not before a press in
 *  step 3); the last screen is left by its button, not by a move. */
export function move(tour: Tour, by: Move): Tour {
  const i = STEPS.indexOf(tour.at);
  const to = (at: Step): Tour => ({ ...tour, at, other: false });
  if (by === "back") return i === 0 ? tour : to(STEPS[i - 1]);
  if (by === "word") return tour.at === "word" ? to("answer") : tour;
  // (the word of step 2 is what moves on from it)
  if (tour.at === "done" || tour.at === "word" || (tour.at === "choice" && !tour.pressed)) return tour;
  return to(STEPS[i + 1]);
}

/** Where the front page keeps the reader whose letter was pressed on it (a rāwī's id): the first step proposes him, and
 *  the key is removed once the introduction is over. Not the reader's own state: it makes no visit a return. */
export const PICKED = "al-mushaf:picked:v1";
export const proposed = (picked: string | null, known: (id: string) => boolean): string => (picked && known(picked) ? picked : TOUR_FIRST);

/** The word a step points to on its page, framed there: step 2's word, and in step 3 the word its choice changes. */
export function ringed(tour: Tour | null, rawi: string, keys: readonly { cat: { key: string }; slots: readonly string[] }[]): string | null {
  if (rawi !== TOUR_RAWI) return null;
  if (tour?.at === "word") return TOUR_WORD;
  return tour?.at === "choice" ? keys.find((k) => k.cat.key === TOUR_KEYS[0])?.slots[0] ?? null : null;
}

/** Whether this is the first opening: nothing is stored, and the link names no page and no reader. */
export const firstOpening = (stored: unknown, hash: string, search: string): boolean =>
  !stored && !/(?:^#|&)(?:r|p)=/.test(hash) && !new URLSearchParams(search).has("rawi");

/** What step 3 says of a press, from what the data did with it (src/settle.ts): `w` is what was pressed on `key`, `from`
 *  and `to` the other choice's way before and after. */
export type Says =
  /** Both read by the rāwī's own defaults: nothing to tell. */
  | { kind: "start" }
  /** The other could not stay: the data does not have `w` with `from`. */
  | { kind: "followed"; key: TourKey; w: string; other: TourKey; from: string; to: string }
  /** `w` is read with every way of the other. */
  | { kind: "both"; key: TourKey; w: string; other: TourKey }
  | { kind: "kept"; key: TourKey; w: string; other: TourKey; to: string };

const wujuh = (cat: SlimCatalogue, key: string) => cat.keys.find((k) => k.key === key)!.wujuh.map((x) => x.wajh);
/** The way each of the two is read by the explicit choice `c`. */
export function read(cat: SlimCatalogue, c: Record<string, string>): Record<TourKey, string> {
  const s = settle(cat, c);
  return Object.fromEntries(TOUR_KEYS.map((k) => [k, s?.choice[k] ?? wujuh(cat, k)[0]])) as Record<TourKey, string>;
}
/** The explicit choice after `wajh` of `key` is pressed in step 3 (`def`: the page's default): a way the other choice keeps
 *  out is taken all the same, what stood in its way cleared (the panel's "Switch"). */
export function choose(cat: SlimCatalogue, explicit: Record<string, string>, key: TourKey, wajh: string, def: string): Record<string, string> {
  const o = offer(cat, explicit, key, wajh);
  const kept = o.open ? explicit : Object.fromEntries(Object.entries(explicit).filter(([k]) => !o.blockers?.includes(k)));
  return press(cat, kept, key, wajh, def);
}
export function says(cat: SlimCatalogue, before: Record<string, string>, after: Record<string, string>, key: TourKey): Says {
  const was = read(cat, before), now = read(cat, after), other = TOUR_KEYS.find((k) => k !== key)!;
  if (TOUR_KEYS.every((k) => now[k] === wujuh(cat, k)[0])) return { kind: "start" };
  const w = now[key], from = was[other], to = now[other];
  if (from !== to && !open(cat, { [key]: w }, other, from)) return { kind: "followed", key, w, other, from, to };
  if (w !== wujuh(cat, key)[0] && wujuh(cat, other).every((x) => open(cat, { [key]: w }, other, x))) return { kind: "both", key, w, other };
  return { kind: "kept", key, w, other, to };
}
