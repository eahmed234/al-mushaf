/** The readings beside the twenty as the site publishes them: in a tree of their own, data/v{schema}-ways/ (docs/packs.md,
 *  "The readings beside the twenty"), so that data/v{schema}/ is the twenty's and no one else's. */
import { BESIDE, rawiOf } from "../src/ruwat.ts";
import type { BesideReading } from "../src/readings.ts";

/** Those the site publishes. */
export { BESIDE };

/** What is wrong with the readings a build has (`built`: its pack folders): not exactly the twenty and those of `beside`, or
 *  one of `beside` that is not of one of the twenty. */
export function readingProblems(built: readonly string[], twenty: readonly string[], beside: readonly BesideReading[] = BESIDE): string[] {
  const out: string[] = [], known = new Set([...twenty, ...beside.map((b) => b.id)]), has = new Set(built);
  for (const b of beside) if (b.of !== rawiOf(b.id) || !twenty.includes(b.of) || twenty.includes(b.id)) out.push(`${b.id}: not a reading of one of the twenty beside his own`);
  for (const id of known) if (!has.has(id)) out.push(`${id}: the build has no packs`);
  for (const id of [...has].sort()) if (!known.has(id)) out.push(`${id}: built, and no reading the site publishes`);
  return out;
}
