/** What the reader keeps and hands over: a copy of his bookmarks and sets (src/backup.ts), the share sheet (src/send.ts), and
 *  everything kept for reading offline (src/offline.ts). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { gzipSync } from "node:zlib";
import { copyName, copyOf, countOf, readCopy, withCopy, type Kept } from "../src/backup.ts";
import type { Bookmark } from "../src/bookmarks.ts";
import { NAME_MAX } from "../src/sets.ts";
import { keepAll, offlineFiles, type Keeper, type Step } from "../src/offline.ts";
import { sendFile, sendText, type Hands } from "../src/send.ts";
import { route } from "../src/sw.ts";
import { dataPath, type DataIndex } from "../src/readings.ts";
import { REPO } from "../scripts/node.ts";

const mark = (rawi: string, slot: string, of: Bookmark["of"] = "ayah"): Bookmark => ({ rawi, slot, of, surah: +slot.split(":")[0], ayah: +slot.split(":")[1], at: 1 });
const set = (name: string, w: string) => ({ name, choices: { badal: w }, atStop: {} });
const RUWAT = ["warsh", "hafs"];
const mine: Kept = { bookmarks: [mark("warsh", "2:1:1"), mark("hafs", "3:1:1", "page")], sets: { warsh: [set("Class", "qasr")] } };

test("a copy brought in on an empty device is what was saved", () => {
  assert.deepEqual(readCopy(copyOf(mine), RUWAT), mine);
  assert.deepEqual(withCopy({ bookmarks: [], sets: {} }, readCopy(copyOf(mine), RUWAT)!), mine);
  assert.equal(copyName(new Date("2026-12-27T10:00:00Z")), "wujuh-2026-12-27.json");
});

test("a copy is added to what is there: twice is as once, and nothing of the reader's own is replaced", () => {
  assert.deepEqual(withCopy(mine, mine), mine);
  const other: Kept = { bookmarks: [mark("warsh", "2:1:1"), mark("warsh", "4:1:1")], sets: { warsh: [set("Class", "tawassut")], hafs: [set("A", "x")] } };
  const both = withCopy(mine, other);
  assert.deepEqual(countOf(both), { bookmarks: 3, sets: 3 });
  assert.deepEqual(both.sets.warsh, [set("Class", "qasr"), set("Class 2", "tawassut")]);
  assert.deepEqual(withCopy(both, other), both);
  const long = "n".repeat(NAME_MAX);
  const named = withCopy({ bookmarks: [], sets: { warsh: [set(long, "a")] } }, { bookmarks: [], sets: { warsh: [set(long, "b")] } });
  assert.ok(named.sets.warsh.length === 2 && named.sets.warsh[1].name.length <= NAME_MAX);
});

test("what is not a copy is refused; what in one is not a bookmark, or of no rāwī here, is passed over", () => {
  for (const bad of ["", "not json", "null", "[]", "{}", JSON.stringify({ kind: "wujuh-copy", version: 2, bookmarks: [] }), JSON.stringify(mine)]) assert.equal(readCopy(bad, RUWAT), null, bad);
  const odd = JSON.stringify({ kind: "wujuh-copy", version: 1, bookmarks: [mark("nobody", "2:1:1"), { rawi: "warsh" }, 7, mark("warsh", "2:1:1")], sets: { nobody: [set("A", "x")], warsh: "no" } });
  assert.deepEqual(countOf(readCopy(odd, RUWAT)!), { bookmarks: 1, sets: 0 });
  assert.deepEqual(countOf(readCopy(JSON.stringify({ kind: "wujuh-copy", version: 1 }), RUWAT)!), { bookmarks: 0, sets: 0 });
});

test("what is of a rāwī's reading by ways this app does not have is kept, and saved again whole", () => {
  const more: Kept = { bookmarks: [mark("hafs-tayyibah", "2:1:1")], sets: { "hafs-tayyibah": [set("A", "x")] } };
  const kept = withCopy(mine, readCopy(copyOf(more), RUWAT)!);
  assert.deepEqual(kept, { bookmarks: [...mine.bookmarks, ...more.bookmarks], sets: { ...mine.sets, ...more.sets } });
  assert.deepEqual(readCopy(copyOf(kept), RUWAT), kept);
  assert.deepEqual(countOf(readCopy(copyOf({ bookmarks: [mark("nobody-tayyibah", "2:1:1")], sets: { "nobody-tayyibah": [set("A", "x")] } }), RUWAT)!), { bookmarks: 0, sets: 0 });
});

test("a text goes by the app's sheet, else the browser's; closed is not failed", async () => {
  const sent: unknown[] = [];
  const app: Hands = { share: { share: async (o) => { sent.push(o); } }, nav: { share: async () => { sent.push("browser"); } } };
  assert.equal(await sendText("x", app), "sent");
  assert.deepEqual(sent, [{ text: "x" }]);
  assert.equal(await sendText("x", { nav: { share: async () => {} } }), "sent");
  assert.equal(await sendText("x", { nav: { share: async () => { throw new DOMException("no", "AbortError"); } } }), "closed");
  assert.equal(await sendText("x", { share: { share: async () => { throw new Error("Share canceled"); } } }), "closed");
  assert.equal(await sendText("x", { nav: { share: async () => { throw new Error("not allowed"); } } }), "none");
  assert.equal(await sendText("x", {}), "none");
});

test("a file: written to the app's cache and handed to its sheet; in a browser only where it takes files", async () => {
  const did: unknown[] = [];
  const app: Hands = { share: { share: async (o) => { did.push(o); } }, files: { writeFile: async (o) => { did.push([o.path, o.directory]); return { uri: "file:///c/a.json" }; } } };
  assert.equal(await sendFile("a.json", "{}", app), "sent");
  assert.deepEqual(did, [["a.json", "CACHE"], { files: ["file:///c/a.json"] }]);
  assert.equal(await sendFile("a.json", "{}", { nav: { canShare: () => true, share: async () => {} } }), "sent");
  assert.equal(await sendFile("a.json", "{}", { nav: { canShare: () => false, share: async () => { throw new Error("never asked"); } } }), "none");
  assert.equal(await sendFile("a.json", "{}", { ...app, files: { writeFile: async () => { throw new Error("full"); } } }), "none");
});

/** A worker that keeps what it is asked, but for the addresses that fail. */
function keeperOf(has: string[], fails: (u: string) => boolean = () => false) {
  const kept = new Set(has), asked: number[] = [];
  const held = async (urls: readonly string[]) => new Set(urls.filter((u) => kept.has(u)));
  const by: Keeper = { held, async keep(urls) { asked.push(urls.length); for (const u of urls) if (!fails(u)) kept.add(u); return held(urls); } };
  return { by, kept, asked };
}
const FILES = Array.from({ length: 20 }, (_, i) => `/f${i}`);

test("everything offline: what is held is not asked again, and it says how far it is", async () => {
  const k = keeperOf(["/f0", "/f3"]), said: Step[] = [];
  assert.equal(await keepAll(FILES, k.by, (s) => said.push(s), () => false), true);
  assert.deepEqual([...k.kept].sort(), [...FILES].sort());
  assert.deepEqual(k.asked, [8, 8, 2]);
  assert.deepEqual(said.map((s) => s.done), [2, 10, 18, 20]);
});

test("everything offline: a file that does not come, or a stop, is never called done, and it goes on from there", async () => {
  const k = keeperOf([], (u) => u === "/f9"), said: Step[] = [];
  assert.equal(await keepAll(FILES, k.by, (s) => said.push(s), () => false), false);
  assert.equal(said.at(-1)!.done, 15);
  assert.equal(await keepAll(FILES, keeperOf([...k.kept]).by, () => {}, () => false), true);
  const s = keeperOf([]);
  assert.equal(await keepAll(FILES, s.by, () => {}, () => s.asked.length === 1), false);
  assert.equal(s.kept.size, 8);
});

const pub = join(REPO, "web/public"), at = join(pub, dataPath(), "index.json");
test("the files to keep are there, are ones the worker keeps, and are of the sizes the pane says", { skip: !existsSync(at) && "nothing published (npm run assets)" }, () => {
  const index = JSON.parse(readFileSync(at, "utf8")) as DataIndex, site = (b: string) => JSON.parse(readFileSync(join(pub, b, "site.json"), "utf8"));
  const bases = (site("").layouts as { base: string }[]).map(({ base }) => ({ base, ayat: Object.values(site(base).ayat as Record<string, { file: string }>).map((a) => a.file) }));
  const files = offlineFiles(index, `/${dataPath()}`, bases, ["/indopak.otf?v=1"]);
  assert.equal(bases.length, 3);
  assert.equal(new Set(files).size, files.length);
  const missed = (fs: string[]) => fs.filter((f) => !existsSync(join(pub, f.split("?")[0])) || !["fixed", "fresh"].includes(route({ url: `https://a.test${f}`, method: "GET" }, "https://a.test")));
  assert.deepEqual(missed(files), []);
  assert.deepEqual(missed(["/sw.js", "/indopak.otf"]), ["/sw.js", "/indopak.otf"], "broken input");
  // what the pane says of them: what comes over the line, and what they take unpacked, with the few MB of the app's own files
  const said = /are about (\d+) MB to download and take (\d+) MB on the device</.exec(readFileSync(join(REPO, "web/index.html"), "utf8"));
  assert.ok(said, "the pane states both sizes");
  const bytes = files.map((f) => readFileSync(join(pub, f.split("?")[0]))), mb = (n: number[]) => n.reduce((x, y) => x + y, 0) / 1e6;
  const down = mb(bytes.map((x) => gzipSync(x).length)), room = mb(bytes.map((x) => x.length));
  const near = (is: number, told: number) => Math.abs(is - told) <= told * 0.15;
  assert.ok(near(down, +said[1]), `${down.toFixed(1)} MB to download`);
  assert.ok(near(room, +said[2]), `${room.toFixed(1)} MB on the device`);
  assert.ok(!near(room, +said[1]), "broken input: the size of the download said for the room");
});
