// Local hosts for trying the app's sync. `stopHost` is check f's (stops and signs). `makeHost` is check d's: a copy of web/public/pack/v5 that differs from the app's seed
// in exactly one bundle and that rāwī's options catalogue, each re-serialised with one extra top-level field the
// reader ignores (so bytes, sha256 and the content-hash file name change, as a real rebuild's would). Served with CORS.
import { createHash } from "node:crypto";
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { join, resolve } from "node:path";

const sha = (b) => createHash("sha256").update(b).digest("hex");

/** The folders of the page layouts after the first (web/scripts/site_files.ts `baseOf`): the app syncs their packs too, each by
 *  its own index. */
const OTHERS = ["indopak13", "indopak16"];

/** What the app asked the host for of the packs, in order: `index.json`, `indopak13/index.json`, a file by its name in the index
 *  (the madd data is the site's, asked for apart from the packs' store). */
export const packRequests = (log) => log.filter((x) => x.path.includes("/pack/v5/")).map((x) => x.path.replace("/pack/v5/", "/").slice(1));
/** The app found its readings current: it says so and asked for the index of each page layout and nothing else of the packs. */
export const foundCurrent = (status, log) =>
  status === "Readings are up to date." && JSON.stringify(packRequests(log).sort()) === JSON.stringify(["index.json", ...OTHERS.map((l) => `${l}/index.json`)].sort());

/** Copy `srcPack` (the app build's pack/v5) to `dir/pack/v5`, change the bundle of `rawi` that holds `page` and that
 *  rāwī's catalogue, update index.json; the other layouts' packs are the app's own, unchanged. Returns what changed. */
export function makeHost(srcPack, dir, rawi, page, probe = 1) {
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(join(dir, "pack"), { recursive: true });
  const dst = join(dir, "pack", "v5");
  cpSync(srcPack, dst, { recursive: true });
  for (const l of OTHERS) {
    mkdirSync(join(dir, l));
    symlinkSync(resolve(srcPack, "..", "..", l, "pack"), join(dir, l, "pack"));
  }
  const indexPath = join(dst, "index.json");
  const index = JSON.parse(readFileSync(indexPath, "utf8"));
  const changed = [];
  const rewrite = (entry) => {
    const old = { file: entry.file, sha256: entry.sha256, bytes: entry.bytes };
    const obj = JSON.parse(readFileSync(join(dst, entry.file), "utf8"));
    obj.packhostProbe = probe;   // the one added top-level field; the reader never looks at it
    const bytes = Buffer.from(JSON.stringify(obj), "utf8");
    const hash = sha(bytes);
    const file = entry.file.replace(/\.[0-9a-f]{16}\.json$/, `.${hash.slice(0, 16)}.json`);
    if (file === entry.file) throw new Error("the new file kept its name");
    writeFileSync(join(dst, file), bytes);
    entry.file = file; entry.sha256 = hash; entry.bytes = bytes.length;
    changed.push({ old, new: { file, sha256: hash, bytes: bytes.length } });
  };
  const key = Object.keys(index.bundles).find((k) => k.startsWith(rawi + "/") && index.bundles[k].pages[0] <= page && page <= index.bundles[k].pages[1]);
  if (!key) throw new Error(`no bundle of ${rawi} holds page ${page}`);
  rewrite(index.bundles[key]);
  rewrite(index.options[rawi]);
  writeFileSync(indexPath, JSON.stringify(index));
  return { dir, rawi, bundleKey: key, changed, files: changed.map((c) => c.new.file) };
}

/** What the stops' host says of a word written the same at a stop, in place of the app's words for it: nothing of a reading. */
export const STOP_PROBE = "Written the same at a stop, says the test's host.";
/** A site whose stops differ from the app's own data in `app` (a web build: dist-app/), as files to serve over it (`serve`'s
 *  `instead`): in the stop bundle of `rawi` that holds `page` the card's words for a word written the same are `STOP_PROBE`, and
 *  the packs are the app's. With `moved` ({rawi, page}) that page is another build's too: its pack bundle, and the stops and
 *  signs made for it (`baseHash` of web/src/stops.ts), so that the app's own stops and signs are not of it. */
export async function stopHost(app, rawi, page, moved = null) {
  const files = new Map(), changed = [];
  const indexes = new Map();
  const edit = async (folder, of, at, change) => {
    if (!indexes.has(folder)) indexes.set(folder, JSON.parse(readFileSync(join(app, folder, "index.json"), "utf8")));
    const { bundles } = indexes.get(folder), key = Object.keys(bundles).find((k) => k.startsWith(`${of}/`) && bundles[k].pages[0] <= at && at <= bundles[k].pages[1]);
    if (!key) throw new Error(`no bundle of ${of} holds page ${at} in ${folder}`);
    const e = bundles[key], obj = JSON.parse(readFileSync(join(app, folder, e.file), "utf8"));
    await change(obj);
    const bytes = Buffer.from(JSON.stringify(obj), "utf8"), hash = sha(bytes), file = e.file.replace(/\.[0-9a-f]{16}\.json$/, `.${hash.slice(0, 16)}.json`);
    if (file === e.file) throw new Error(`${e.file}: the change changed nothing`);
    Object.assign(e, { file, sha256: hash, bytes: bytes.length });
    files.set(`/${folder}/${file}`, bytes);
    changed.push(`${folder}/${file}`);
  };
  await edit("stop/v1", rawi, page, (b) => { b.ends.same.en = STOP_PROBE; });
  if (moved) {
    const { baseHash } = await import("../../../web/src/stops.ts");
    let base;
    await edit("pack/v5", moved.rawi, moved.page, async (b) => { const p = b.pages[String(moved.page)]; p.view.packhostProbe = 1; base = await baseHash(p); });
    for (const folder of ["stop/v1", "madd/v1"]) await edit(folder, moved.rawi, moved.page, (b) => { b.pages[String(moved.page)].base = base; });
  }
  for (const [folder, index] of indexes) files.set(`/${folder}/index.json`, Buffer.from(JSON.stringify(index), "utf8"));
  return { files, changed };
}

/** Serve `dir` (it holds pack/v5/…) with CORS. `corrupt`: file names whose served bytes get one byte flipped
 *  (same length, so only the sha256 is wrong). `instead`: files by path served in place of the folder's, or besides them.
 *  Returns {port, log, close}; `log` lists every request path served. */
export function serve(dir, port, { corrupt = [], instead = new Map() } = {}) {
  const log = [];
  const server = createServer((req, res) => {
    const p = decodeURIComponent(new URL(req.url, "http://x").pathname);
    res.setHeader("Access-Control-Allow-Origin", "*");
    res.setHeader("Access-Control-Allow-Headers", "*");
    res.setHeader("Cache-Control", p.endsWith("index.json") ? "max-age=0, must-revalidate" : "public, max-age=31536000, immutable");
    if (req.method === "OPTIONS") { res.statusCode = 204; res.end(); return; }
    const f = join(dir, p);
    if (!instead.has(p) && (!f.startsWith(dir) || !existsSync(f) || p.endsWith("/"))) { res.statusCode = 404; res.end("not found"); log.push({ path: p, status: 404 }); return; }
    let b = instead.get(p) ?? readFileSync(f);
    if (corrupt.some((c) => p.endsWith(c))) { b = Buffer.from(b); b[b.length >> 1] ^= 0x01; }
    res.setHeader("content-type", p.endsWith(".json") ? "application/json" : "application/octet-stream");
    res.end(b);
    log.push({ path: p, status: 200, bytes: b.length });
  });
  return new Promise((ok, no) => { server.once("error", no); server.listen(port, "127.0.0.1", () => ok({ port, log, close: () => new Promise((r) => { server.closeAllConnections?.(); server.close(r); }) })); });
}
