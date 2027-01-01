/** The reader's shell (src/reader.ts, src/reader/): a link's choices beside the reader's own, the view's boxes, what is read where a
 *  rāwī cannot be loaded, and that the page is wired to these. Each with an input it must refuse. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { knownChoices, lentChoices, shownBoxes } from "../src/sets.ts";
import { firstThatLoads } from "../src/load.ts";
import { differSaid, useLang } from "../src/i18n.ts";
import { readerSource } from "./reader_sources.ts";

test("a link's choices are read without taking the place of the reader's own, until he changes one", () => {
  const read: Record<string, Record<string, string>> = { warsh: { badal: "tul" }, hafs: {} };
  const lent = lentChoices(read);
  lent.lend("warsh", { badal: "qasr" });
  assert.deepEqual([read.warsh, lent.stored().warsh, lent.lentFor("warsh")], [{ badal: "qasr" }, { badal: "tul" }, true]);
  lent.back();
  assert.deepEqual([read.warsh, lent.lentFor("warsh")], [{ badal: "tul" }, false]);
  // one who had chosen nothing is given back nothing
  lent.lend("qalun", { sila: "sila" });
  assert.ok(!("qalun" in lent.stored()));
  lent.back();
  assert.ok(!("qalun" in read));
  // his own change: what is shown is stored
  lent.lend("warsh", { badal: "qasr" });
  assert.equal(lent.keep("hafs"), false, "a change for another rāwī is not this one");
  assert.equal(lent.keep("warsh"), true);
  assert.deepEqual(lent.stored().warsh, { badal: "qasr" });
  // broken input: a link with what he has already is not told as the link's
  lent.lend("warsh", { badal: "qasr" });
  assert.equal(lent.lentFor("warsh"), false);
});

test("a link's choice that names nothing is left out and counted", () => {
  const values = (k: string) => (k === "badal" ? ["qasr", "tul"] : undefined);
  assert.deepEqual(knownChoices({ badal: "nonsense" }, values), { choice: {}, unknown: 1 });
  assert.deepEqual(knownChoices({ nothing: "qasr", badal: "tul" }, values), { choice: { badal: "tul" }, unknown: 1 });
  // broken input: one that names something is not counted
  assert.deepEqual(knownChoices({ badal: "qasr" }, values), { choice: { badal: "qasr" }, unknown: 0 });
});

test("the view's boxes: what the link names, else what the reader set", () => {
  const kept = { marks: false, highlight: true, ruku: true };
  assert.deepEqual(shownBoxes({}, kept), kept);
  assert.deepEqual(shownBoxes({ marks: true, highlight: false }, kept), { marks: true, highlight: false, ruku: true });
  assert.deepEqual(shownBoxes({}, {}), { marks: true, highlight: false, ruku: false });
});

test("where the rāwī asked for cannot be loaded, the first of the others that can is read", async () => {
  const asked: string[] = [];
  const load = async (id: string) => { asked.push(id); if (id !== "warsh") throw new Error("offline"); return 3; };
  const log = console.error;
  console.error = () => {};
  try {
    assert.deepEqual(await firstThatLoads(["qalun", "hafs", "qalun", "warsh"], load), { id: "warsh", got: 3 });
    assert.deepEqual(asked, ["qalun", "hafs", "warsh"]);
    // broken input: none can
    assert.equal(await firstThatLoads(["qalun"], load), null);
  } finally { console.error = log; }
});

test("one word that differs is said in the singular, in both languages", () => {
  for (const lang of ["en", "ar"] as const) {
    useLang(lang);
    assert.notEqual(differSaid(1, "1"), differSaid(2, "1"), lang);
    assert.notEqual(differSaid(1, "1", true), differSaid(2, "1", true), lang);
  }
  useLang("en");
  assert.equal(differSaid(1, "1"), "1 word differs on this page");
  assert.equal(differSaid(2, "<b>2</b>"), "<b>2</b> words differ on this page");
});

/** What the reader (src/reader.ts, src/reader/), which no test can load, has to do with the above. */
const WIRED: [name: string, as: RegExp][] = [
  ["a link to another layout brings its print for the visit", /visit = visitOf\(settings, linkLayout\(opened\.hash, location\.search\), layout\.id\);/],
  ["what the link brought is not stored", /setItem\(EDITION_STORE, JSON\.stringify\(visit\.stored\(\)\)\)/],
  ["a script, signs or divisions he changes are his", /visit\.set\(\{ script: id \}\);[\s\S]*?visit\.set\(\{ pauses: id \}\);[\s\S]*?visit\.set\(\{ divisions: id \}\);/],
  ["a layout he chooses is his, with its print's three", /visit\.set\(onLayout\(id\)\);\n +keepSettings\(\);/],
  ["a rāwī is changed to only once his files are in", /const mine = \+\+taking;\n +if \(!await canRead\(id\) \|\| mine !== taking\) return false;\n +const was = rawiSel\.value;/],
  ["a layout is kept only once its page is in", /await pageThere\(to, there, rawi, word, page\);\n +\} catch[\s\S]*?return;\n +\}\n +turner\.cancel\(\);\n +storePlace\(page\);\n +state\.leaving = true;/],
  ["the reader's own choices are the stored ones", /JSON\.stringify\(\{ choices: lent\.stored\(\), atStop \}\)/],
  ["a choice he changes is his", /if \(!state\.tour && lent\.keep\(rawi\)\) showLinkNote\(null\);/],
  ["the place is carried by its word", /const slot = carried\.at\(first\);/],
  ["a link's boxes over the reader's own", /shownBoxes\(s, boxes\)/],
  ["no debug numbers on a visit to the site", /if \(DEV \|\| "Capacitor" in globalThis\) \(window as any\)\.__last =/],
  ["the tab is named by the place and the rāwī", /document\.title = \[said, t\("p\. \{0\}", page\), NAMES\[rawiSel\.value\]/],
  ["Escape shuts the naming of a set, not the margin", /e\.key === "Escape" && at\.id === "set-name"\) \{\n +e\.preventDefault\(\);\n +e\.stopPropagation\(\);/],
  ["a replaced set comes back", /state\.undo = \{ rawi, said: t\("Replaced the set \{0\}\.", name\), back: \(\) => \{ keepSets\(withSet\(state\.sets, rawi, old\)\)/],
  ["the filter by a place", /placeAsked\(q, ayahOf\(k\.slot\), k\.verse\)/],
  ["no row for an āyah there is not", /total = ayah !== null \? noSuchAyah\(ix, s\.n, ayah\) : null;/],
  ["an unknown cmp= is told", /if \(other && !here\(other\)\) notes\.push\(/],
  ["a place that is not there is told", /if \(found === false\) notes\.push\(/],
];
test("the page is wired to them", () => {
  const reader = readerSource();
  for (const [name, as] of WIRED) {
    assert.match(reader, as, name);
    assert.doesNotMatch(reader.replace(as, ""), as, `broken input: ${name}`);
  }
});
