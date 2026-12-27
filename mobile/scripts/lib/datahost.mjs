// A local site for trying the app's sync: the app build's own data/v{schema}/ with two files of one part changed, served
// with CORS. Nothing of a reading is changed. In the words' file the madd rows of one rāwī's words on one page lose their
// letters, so that the page is drawn without the ṭūl signs it has there; in the stops' file the card's words for a word
// written the same at a stop are the host's. The files are named and the index is checked by the web's own functions
// (web/scripts/data_tree.ts, web/src/readings.ts), and no tree is served that is not what its index says.
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { join } from "node:path";
import { dataTreeProblems, filesOf, put } from "../../../web/scripts/data_tree.ts";
import { dataPath, indexFiles, slotsOf } from "../../../web/src/readings.ts";

/** The folder of the readings, under a web build's root and on a site: "data/v{schema}/". */
export const DATA = dataPath();
/** What the changed stops' file says of a word written the same at a stop, in place of the app's words for it. */
export const STOP_PROBE = "Written the same at a stop, says the test's host.";

/** The index of the web build (or host) at `root`. */
export const readIndex = (root) => JSON.parse(readFileSync(join(root, DATA, "index.json"), "utf8"));
const readFile = (root, entry) => JSON.parse(readFileSync(join(root, DATA, entry.file), "utf8"));

/** The files that `now` lists and `was` does not: what a device with `was` has to download. */
export const newFiles = (was, now) => { const had = new Set(indexFiles(was).map((e) => e.file)); return indexFiles(now).filter((e) => !had.has(e.file)); };

/** What the app asked the host for, in order, as paths under its root. */
export const requests = (log) => log.map((x) => x.path.slice(1));
/** The app found its readings current: it says so and asked for the index and nothing else. */
export const foundCurrent = (status, log) => status === "Readings are up to date." && JSON.stringify(requests(log)) === JSON.stringify([`${DATA}index.json`]);

/** A page of the 15-line layout in the build at `root`: its page file's entry for it, and the part its first word is in. */
export function pageWords(root, page) {
  const index = readIndex(root);
  const file = index.layouts.madinah15.pages.find((e) => page >= e.pages[0] && page <= e.pages[1]);
  if (!file) throw new Error(`no file of madinah15 has page ${page}`);
  const pg = readFile(root, file).pages[page], [part, from] = pg.at;
  return { index, pg, part, from, to: Math.min(from + pg.words, index.parts[part].words) };
}

/** Copy the data of the web build `app` to `dir` and change the two files of the part of `page` as said above, for `rawi`.
 *  `probe` makes each build of the host its own. Returns what changed, and `slot`: a word of the page whose card says
 *  `STOP_PROBE` when it is stopped on. */
export function makeHost(app, dir, rawi, page, probe = 1) {
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(join(dir, DATA), { recursive: true });
  cpSync(join(app, DATA), join(dir, DATA), { recursive: true });
  const { index, pg, part, from, to } = pageWords(dir, page), entry = index.parts[part];
  const stems = new Map(filesOf(index).map(([stem, e]) => [e.file, stem]));
  const changed = [];
  /** Writes the file under its new content's name, takes the old one away, and puts the new one in the index. */
  const rewrite = (key, change) => {
    const old = entry[key], obj = readFile(dir, old);
    change(obj);
    obj.hostProbe = probe;   // a field no reader looks at
    const now = put(join(dir, DATA), stems.get(old.file), JSON.stringify(obj));
    if (now.file === old.file) throw new Error(`${old.file}: the change changed nothing`);
    rmSync(join(dir, DATA, old.file));
    entry[key] = now;
    changed.push({ old, new: now });
    return now;
  };
  let slot = null, maddRows = 0;
  const text = rewrite("text", (f) => {
    const w = f.ruwat[rawi].w;
    for (let i = from; i < to; i++) {
      const word = f.words[w[i]];
      if (!word?.[2]) continue;
      // [rule, madd, start, end] to [rule, madd]: a row with no letter draws no sign of its own (web/src/madd.ts)
      word[2] = Object.fromEntries(Object.entries(word[2]).map(([t, rows]) => [t, rows.map(([r, k]) => (maddRows++, [r, k]))]));
    }
  });
  const slots = slotsOf(readFile(dir, text)), own = pg.ruwat[rawi][2]?.stops?.rows ?? {};
  const stop = rewrite("stop", (f) => {
    if (!f.names.ends?.same) throw new Error("the stops' file has no words for a word written the same at a stop");
    f.names.ends.same.en = STOP_PROBE;
    for (let i = from; i < to && !slot; i++) {
      const row = f.rows[f.ruwat[rawi][i]];
      if (!row || row.e !== "same" || Object.hasOwn(own, slots[i])) continue;
      const items = row.f[row.d ?? 0][2];   // [word, item, …]: 0 is the word itself, which keeps its letters
      if (items && !items.some((x, k) => k % 2 === 0 && x === 0 && Object.hasOwn(f.items[items[k + 1]], "text"))) slot = slots[i];
    }
  });
  if (!maddRows) throw new Error(`${rawi} has no madd row on page ${page}`);
  if (!slot) throw new Error(`${rawi} has no word on page ${page} written the same at a stop`);
  writeFileSync(join(dir, DATA, "index.json"), JSON.stringify(index));
  return { dir, rawi, page, slot, part, maddRows, changed, text, stop };
}

/** Serve `dir` (it holds data/v{schema}/) with CORS, after checking that its data is what its index says. `corrupt`: file
 *  names whose served bytes get one byte flipped (same length, so only the sha256 is wrong). `gone`: paths answered 404.
 *  Returns {port, log, close}; `log` lists every request path served. */
export function serve(dir, port, { corrupt = [], gone = [] } = {}) {
  const wrong = dataTreeProblems(join(dir, DATA));
  if (wrong.length) return Promise.reject(new Error(`the host's data is not its index:\n  ${wrong.slice(0, 10).join("\n  ")}`));
  const log = [];
  const server = createServer((req, res) => {
    const p = decodeURIComponent(new URL(req.url, "http://x").pathname);
    res.setHeader("Access-Control-Allow-Origin", "*");
    res.setHeader("Access-Control-Allow-Headers", "*");
    res.setHeader("Cache-Control", p.endsWith("index.json") ? "max-age=0, must-revalidate" : "public, max-age=31536000, immutable");
    if (req.method === "OPTIONS") { res.statusCode = 204; res.end(); return; }
    const f = join(dir, p);
    if (gone.includes(p) || !f.startsWith(dir) || !existsSync(f) || p.endsWith("/")) { res.statusCode = 404; res.end("not found"); log.push({ path: p, status: 404 }); return; }
    let b = readFileSync(f);
    if (corrupt.some((c) => p.endsWith(c))) { b = Buffer.from(b); b[b.length >> 1] ^= 0x01; }
    res.setHeader("content-type", p.endsWith(".json") ? "application/json" : "application/octet-stream");
    res.end(b);
    log.push({ path: p, status: 200, bytes: b.length });
  });
  return new Promise((ok, no) => { server.once("error", no); server.listen(port, "127.0.0.1", () => ok({ port, log, close: () => new Promise((r) => { server.closeAllConnections?.(); server.close(r); }) })); });
}
