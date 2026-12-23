// A local pack host for trying the app's sync (check d): a copy of web/public/pack/v5 that differs from the app's seed
// in exactly one bundle and that rāwī's options catalogue, each re-serialised with one extra top-level field the
// reader ignores (so bytes, sha256 and the content-hash file name change, as a real rebuild's would). Served with CORS.
import { createHash } from "node:crypto";
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { join } from "node:path";

const sha = (b) => createHash("sha256").update(b).digest("hex");

/** Copy `srcPack` (web/public/pack/v5) to `dir/pack/v5`, change the bundle of `rawi` that holds `page` and that
 *  rāwī's catalogue, update index.json. Returns what changed. */
export function makeHost(srcPack, dir, rawi, page, probe = 1) {
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(join(dir, "pack"), { recursive: true });
  const dst = join(dir, "pack", "v5");
  cpSync(srcPack, dst, { recursive: true });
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

/** Serve `dir` (it holds pack/v5/…) with CORS. `corrupt`: file names whose served bytes get one byte flipped
 *  (same length, so only the sha256 is wrong). Returns {port, log, close}; `log` lists every request path served. */
export function serve(dir, port, { corrupt = [] } = {}) {
  const log = [];
  const server = createServer((req, res) => {
    const p = decodeURIComponent(new URL(req.url, "http://x").pathname);
    res.setHeader("Access-Control-Allow-Origin", "*");
    res.setHeader("Access-Control-Allow-Headers", "*");
    res.setHeader("Cache-Control", p.endsWith("index.json") ? "max-age=0, must-revalidate" : "public, max-age=31536000, immutable");
    if (req.method === "OPTIONS") { res.statusCode = 204; res.end(); return; }
    const f = join(dir, p);
    if (!f.startsWith(dir) || !existsSync(f) || p.endsWith("/")) { res.statusCode = 404; res.end("not found"); log.push({ path: p, status: 404 }); return; }
    let b = readFileSync(f);
    if (corrupt.some((c) => p.endsWith(c))) { b = Buffer.from(b); b[b.length >> 1] ^= 0x01; }
    res.setHeader("content-type", p.endsWith(".json") ? "application/json" : "application/octet-stream");
    res.end(b);
    log.push({ path: p, status: 200, bytes: b.length });
  });
  return new Promise((ok, no) => { server.once("error", no); server.listen(port, "127.0.0.1", () => ok({ port, log, close: () => new Promise((r) => { server.closeAllConnections?.(); server.close(r); }) })); });
}
