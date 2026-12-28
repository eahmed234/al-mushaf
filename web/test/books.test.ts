/** The names of the books cited (src/books.ts): every slug in the published catalogues and stop data has one. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { BOOKS, WORKS, type Work } from "../src/books.ts";
import { saidCites, useLang } from "../src/i18n.ts";
import { citeLine } from "../src/options.ts";
import type { StopFile } from "../src/readings.ts";
import { publishedFile, publishedIndex, REPO } from "../scripts/node.ts";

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

/** What is wrong with the bibliography: a book of tools/books.tsv that it lacks (but for those of `NOT_LISTED`), one that
 *  is not there, a link to another book, a line without its Arabic. */
/** al-Buhūr is kept and not used (docs/sources.md); the rest are for the readings beside the twenty, which no page names yet. */
const NOT_LISTED = ["buhur", "rawd", "ahsan", "ithaf"];
function bibliographyFaults(works: readonly Work[]): string[] {
  const kept = new Map(readFileSync(join(REPO, "tools/books.tsv"), "utf8").trim().split("\n").slice(1).map((l) => l.split("\t")).map(([slug, book]) => [slug, Number(book)]));
  const listed = works.flatMap((w) => w.slugs), arabic = (s: string) => /[ء-ي]/u.test(s) && !/\p{Script=Latin}/u.test(s);
  return [
    ...[...kept.keys()].filter((s) => !NOT_LISTED.includes(s) && !listed.includes(s)).map((s) => `${s} is not listed`),
    ...listed.filter((s) => NOT_LISTED.includes(s)).map((s) => `${s} is not to be listed`),
    ...listed.filter((s) => !kept.has(s)).map((s) => `${s} is no book of tools/books.tsv`),
    ...works.filter((w) => kept.get(w.slugs[0]) !== w.aljam3).map((w) => `${w.slugs[0]} leads to another book`),
    ...works.filter((w) => ![w.title, w.author, w.print].every((x) => x.en && arabic(x.ar))).map((w) => `${w.slugs[0]} is not whole in Arabic`),
  ];
}

test("the bibliography lists every book the twenty are read from, once, each with its own link and in both languages", () => {
  const works = WORKS.flatMap((g) => g.works);
  assert.deepEqual(bibliographyFaults(works), []);
  assert.equal(new Set(works.flatMap((w) => w.slugs)).size, works.flatMap((w) => w.slugs).length);
  // broken input: a book left out, one of no list, a wrong link, a title left in Latin letters, a book of the readings beside the twenty
  const [wafi, ...rest] = works;
  assert.deepEqual(bibliographyFaults(rest), ["wafi is not listed"]);
  assert.deepEqual(bibliographyFaults([{ ...wafi, slugs: ["wafi", "nashr"], aljam3: 1, title: { en: "al-Wāfī", ar: "al-Wāfī" } }, ...rest]),
    ["nashr is no book of tools/books.tsv", "wafi leads to another book", "wafi is not whole in Arabic"]);
  assert.deepEqual(bibliographyFaults([...works, { ...wafi, slugs: ["rawd"], aljam3: 16616 }]), ["rawd is not to be listed"]);
});
