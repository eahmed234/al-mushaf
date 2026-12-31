/** What a corpus unit is (test/corpus_units.ts lists them): its items, and what to check on one item. A module of this folder
 *  has a unit or a few that share their checks, and imports what they run and no more, for that is what an edit makes them
 *  check again (test/corpus.ts `codeFiles`). */
import { createHash } from "node:crypto";

export const sha256 = (...parts: (string | Uint8Array)[]): string => {
  const h = createHash("sha256");
  for (const p of parts) { h.update(p); h.update("\u0000"); }
  return h.digest("hex");
};

/** One check on an item, cached on its own: `key` is the sha256 of the bytes it reads; `run` throws when the item
 *  fails, else returns its contribution (JSON, or a promise of it) to the unit's totals. An item's parts that share work (one view's
 *  layouts) share it through what `prepare` closes over. */
export interface Part {
  name: string;
  key: string;
  run(): unknown;
}
export interface Prepared {
  parts: Part[];
}
/** The one part of an item with a single check: its contribution is the item's own (not under a name). */
export const one = (key: string, run: () => unknown): Prepared => ({ parts: [{ name: "", key, run }] });
export interface Unit {
  id: string;
  /** the other files whose bytes decide a verdict: read by the checks, not imported (the code key has what is) */
  files: string[];
  items(): string[];
  /** items per job, and the order of jobs (higher first) */
  chunk: number;
  weight: number;
  /** what the items of a job share work by (a page, whose lines are fitted once): those that follow one another with the same
   *  are not divided between two jobs, however many they are */
  group?(id: string): string;
  /** a worker's setup, once (the font) */
  init?(): Promise<void>;
  prepare(id: string): Prepared;
}
