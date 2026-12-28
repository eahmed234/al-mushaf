/** The readings beside the twenty in the app (src/beside.ts): asked for only when turned on, their names, the switch, the
 *  ways a reading stands in, and a link to one while it is not open. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { besideEntry, keptAs, makeBeside, ownEntry, readSoHtml, stillParked, tariqHtml, treeProblem, verseReader } from "../src/beside.ts";
import { unknownRawiNotice } from "../src/link.ts";
import type { DataIndex } from "../src/readings.ts";
import { BESIDE } from "../src/ruwat.ts";
import type { DataSource } from "../src/source.ts";
import type { Way, Ways } from "../src/ways.ts";

const index = { schema: 6, ruwat: { "hafs-tayyibah": {} }, readings: [...BESIDE], layouts: { madinah15: {} }, parts: [] } as unknown as DataIndex;
const source = (i: DataIndex): DataSource => ({ index: i, json: async () => { throw new Error("no file is read by opening"); } });

test("the tree is asked for only when loaded: once, and again after a failure", async () => {
  let asked = 0, answer: DataSource | Error = new Error("offline");
  const b = makeBeside(async () => { asked++; if (answer instanceof Error) throw answer; return answer; }, "madinah15");
  assert.deepEqual([asked, b.tree, b.loading, b.failed], [0, null, false, false]);
  const quiet = console.error;
  console.error = () => {};
  try { assert.equal(await b.load(), null); } finally { console.error = quiet; }
  assert.deepEqual([asked, b.failed], [1, true]);
  answer = source(index);
  const [one, two] = await Promise.all([b.load(), b.load()]);
  assert.ok(one && one === two && one === b.tree && one === await b.load());
  assert.deepEqual([asked, b.failed, b.loading, one.besides[0].id], [2, false, false, "hafs-tayyibah"]);
});

test("an index that does not say what its readings are is refused", async () => {
  assert.equal(treeProblem(index), null);
  assert.equal(treeProblem({ ...index, readings: undefined }), "the index names no reading");
  assert.match(treeProblem({ ...index, ruwat: { hafs: {} } } as unknown as DataIndex)!, /names hafs-tayyibah and has hafs/);
  assert.equal(treeProblem({ ...index, readings: [{ ...BESIDE[0], of: "warsh" }] }), "hafs-tayyibah is not a reading of warsh");
  const b = makeBeside(async () => source({ ...index, readings: [] }), "madinah15"), quiet = console.error;
  console.error = () => {};
  try { assert.equal(await b.load(), null); } finally { console.error = quiet; }
  assert.deepEqual([b.tree, b.failed], [null, true]);
});

const hafs = { id: "hafs", en: "Ḥafṣ", ar: "حفص", qari: "asim", qariEn: "ʿĀṣim", group: "seven" as const, tariq: "shatibiyyah" as const, label: "Ḥafṣ", full: "Ḥafṣ ʿan ʿĀṣim" };

test("a reading beside the twenty is named with its ways, and the rāwī's own with his where the two are side by side", () => {
  const b = BESIDE[0];
  assert.deepEqual([besideEntry(hafs, b).id, besideEntry(hafs, b).label, besideEntry(hafs, b).full],
    ["hafs-tayyibah", "Ḥafṣ · al-Ṭayyibah", "Ḥafṣ ʿan ʿĀṣim · al-Ṭayyibah"]);
  assert.equal(ownEntry(hafs, b).label, "Ḥafṣ · al-Shāṭibiyyah");
});

test("the switch is there only for a rāwī with other ways, and the warning only while one is read", () => {
  assert.equal(tariqHtml("warsh", BESIDE), "");
  const own = tariqHtml("hafs", BESIDE), other = tariqHtml("hafs-tayyibah", BESIDE);
  assert.match(own, /data-tariq="hafs" aria-checked="true"[^]*data-tariq="hafs-tayyibah" aria-checked="false"/);
  assert.match(other, /data-tariq="hafs" aria-checked="false"[^]*data-tariq="hafs-tayyibah" aria-checked="true"/);
  assert.deepEqual([/do not learn or recite from it/.test(own), /do not learn or recite from it/.test(other)], [false, true]);
});

const way = (id: string, name: string, via: string): Way => ({ id, name, via, cite: ["rawd 156"], gives: [] });
const list = (xs: string[]) => xs.join(" and ");

test("read so in: the books by name, the count of ways, and opened every chain with its pages", () => {
  const stand = [way("a", "Book A", "x < y"), way("b", "Book B", "x"), way("c", "Book A", "z"), way("d", "Book C", "x")];
  const two = readSoHtml(stand.slice(0, 3), 5, false, list), more = readSoHtml(stand, 5, true, list);
  assert.match(two, /<summary>Read so in <b>Book A<\/b> and <b>Book B<\/b> \(3 of 5 ways\)<\/summary>/);
  assert.match(more, /^<details class="readso" open><summary>Read so in <b>Book A<\/b>, <b>Book B<\/b> and 1 more \(4 of 5 ways\)/);
  assert.equal(more.match(/class="chain"/g)!.length, 4);
  assert.equal(more.match(/<li>/g)!.length, 3);
  assert.match(more, /al-Rawḍ al-Naḍīr 156/);
  assert.equal(readSoHtml([], 5, false, list), "");
});

test("a link to a reading beside the twenty that is not open says why", () => {
  const has = (id: string) => id === "hafs";
  assert.equal(unknownRawiNotice("hafs-tayyibah", has, "Ḥafṣ", "off"), "The link is to an experimental reading, which Settings turns on. Showing Ḥafṣ instead.");
  assert.equal(unknownRawiNotice("hafs-tayyibah", has, "Ḥafṣ", "failed"), "The experimental reading did not load. Check the connection. Showing Ḥafṣ instead.");
  // an id that is no reading at all is not promised to Settings
  assert.doesNotMatch(unknownRawiNotice("hafs-zzz", has, "Ḥafṣ", "off") ?? "", /experimental/);
  assert.equal(unknownRawiNotice("hafs-tayyibah", () => true, "Ḥafṣ", "off"), null);
});

test("the reading beside the twenty that did not open is still the last one read, until another is chosen", () => {
  const own = "hafs-tayyibah", open = (id: string) => id === own, shut = () => false;
  // read in its place while it is off or did not load: it is kept. (Broken input, the fault of 2026-12-28: his own kept over it)
  assert.equal(keptAs("hafs", stillParked(own, "hafs", shut), shut), own);
  // it is open and he chose his own reading, or went to another rāwī: that is the last one
  assert.equal(stillParked(own, "hafs", open), null);
  assert.equal(keptAs("hafs", own, open), "hafs");
  assert.equal(stillParked(own, "warsh", shut), null);
  assert.equal(keptAs("warsh", own, shut), "warsh");
  assert.equal(keptAs("hafs", null, shut), "hafs");
});

test("a verse stands for what is inherited, and none for an option of the ways", () => {
  const over = { over: [{ key: "munfasil" }, { key: "sakt_al", also: ["sakt_mafsul"] }, { key: "farsh:2:245:14" }, { key: "idgham_saghir@7:176:20" }] } as unknown as Ways;
  assert.equal(verseReader("hafs-tayyibah", over, "madd_arid"), "hafs");
  assert.equal(verseReader("warsh", undefined, "munfasil"), "warsh");
  for (const [rule, slot] of [["munfasil"], ["sakt_mafsul"], ["farsh", "2:245:14"], ["idgham_saghir", "7:176:20"]] as const) assert.equal(verseReader("hafs-tayyibah", over, rule, slot), null, rule);
  // another word of the same category or table is inherited
  assert.equal(verseReader("hafs-tayyibah", over, "idgham_saghir", "11:42:14"), "hafs");
  assert.equal(verseReader("hafs-tayyibah", over, "farsh", "2:247:1"), "hafs");
});
