/** The names of the books cited (src/books.ts): every slug in the published catalogues and stop data has one. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { BOOKS } from "../src/books.ts";
import { saidCites, useLang } from "../src/i18n.ts";
import { citeLine } from "../src/options.ts";

const PUB = new URL("../public/", import.meta.url);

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
function files(dir: URL): URL[] {
  if (!existsSync(dir)) return [];
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? files(new URL(`${e.name}/`, dir)) : e.name.endsWith(".json") ? [new URL(e.name, dir)] : []);
}
const unnamed = (got: Iterable<string>) => [...got].filter((s) => !Object.hasOwn(BOOKS, s)).sort();

const catalogues = [new URL("pack/v5/options/", PUB), new URL("indopak13/pack/v5/options/", PUB), new URL("indopak16/pack/v5/options/", PUB)];

test("every book the published catalogues and stop data cite has a name", { skip: !existsSync(catalogues[0]) && "nothing published (npm run assets)" }, () => {
  const got = new Set<string>();
  for (const dir of catalogues) for (const f of files(dir)) slugs(JSON.parse(readFileSync(f, "utf8")), got);
  // (a bundle in eight of each rāwī's stops: every book is in many)
  for (const f of files(new URL("stop/v1/madinah15/", PUB)).filter((_, i) => i % 8 === 0)) slugs(JSON.parse(readFileSync(f, "utf8")), got);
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
