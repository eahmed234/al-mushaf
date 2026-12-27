/** The names of the books cited (src/books.ts): every slug in the published catalogues and stop data has one. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { BOOKS } from "../src/books.ts";
import { saidCites, useLang } from "../src/i18n.ts";
import { citeLine } from "../src/options.ts";
import type { StopFile } from "../src/readings.ts";
import { publishedFile, publishedIndex } from "../scripts/node.ts";

/** The book of each cite anywhere in a published file (a `cite` or `cites` field; a stop's ways and forms hold them in
 *  lists, found by their look). "as_hafs" is no book (options.ts `citeLine`). */
function slugs(x: unknown, out: Set<string>, within = false): Set<string> {
  if (typeof x === "string") {
    const m = /^([a-z][a-z\d_./-]*?)(?: \d[\d, -]*)?$/u.exec(x);
    if (within && m && m[1] !== "as_hafs") out.add(m[1]);
  } else if (Array.isArray(x)) for (const i of x) slugs(i, out, within || (typeof i === "string" && /^[a-z][a-z\d-]* \d/u.test(i)));
  else if (x && typeof x === "object") for (const [k, v] of Object.entries(x)) slugs(v, out, within || k === "cite" || k === "cites");
  return out;
}
const unnamed = (got: Iterable<string>) => [...got].filter((s) => !Object.hasOwn(BOOKS, s)).sort();

const index = publishedIndex();

test("every book the published catalogues and stop data cite has a name", { skip: !index && "nothing published (npm run assets)" }, () => {
  const got = new Set<string>();
  for (const l of Object.values(index!.layouts)) for (const f of Object.values(l.options)) slugs(publishedFile(f.file), got);
  for (const p of index!.parts) slugs(publishedFile<StopFile>(p.stop.file), got);
  assert.ok(got.has("wafi") && got.has("idah") && got.has("budur"), [...got].join(", "));
  assert.deepEqual(unnamed(got), []);
  // broken input: a catalogue citing a book the table does not know
  assert.deepEqual(unnamed(slugs({ keys: [{ wujuh: [{ cites: ["nashr 12", "wafi 4-5", "as_hafs"] }] }] }, new Set())), ["nashr"]);
});

test("a cite is read out by the book's name, its pages with a dash", () => {
  assert.equal(saidCites(citeLine(["wafi 98-103", "budur 232", "budur 30"])), "al-Wāfī 98–103 · al-Budūr al-Zāhirah 30, 232");
  assert.equal(saidCites(citeLine(["as_hafs", "data/counts.yaml"])), "as Ḥafṣ · the āyah counts");
  useLang("ar");
  try {
    assert.equal(saidCites("wafi 75, 80 · budur 30-31"), "الوافي ٧٥، ٨٠ · البدور الزاهرة ٣٠–٣١");
    for (const b of Object.values(BOOKS)) assert.ok(/[ء-ي]/u.test(b.ar) && !/\p{Script=Latin}/u.test(b.ar), b.ar);
  } finally { useLang("en"); }
  // broken input: a slug the table does not know is left as it came
  assert.equal(saidCites("nashr 12"), "nashr 12");
});
