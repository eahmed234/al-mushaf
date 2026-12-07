// Serve www/ (the mirrored site and the harness) on http://127.0.0.1:8798 for a check in a desktop browser before the
// app is built. Like the Capacitor shell, a missing file is a 404 (no fallback to index.html) and .wasm is
// application/wasm.   node scripts/serve.mjs [--port N] [--dir www]
import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { extname, join, normalize, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const root = resolve(opt("--dir", fileURLToPath(new URL("../www", import.meta.url))));
const port = +opt("--port", 8798);
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".json": "application/json", ".wasm": "application/wasm", ".otf": "font/otf", ".txt": "text/plain; charset=utf-8" };
if (!existsSync(join(root, "index.html"))) { console.error(`serve: no ${root}/index.html: run npm run mirror first`); process.exit(1); }

createServer((req, res) => {
  let path = decodeURIComponent(new URL(req.url, "http://x").pathname);
  if (path.endsWith("/")) path += "index.html";
  const file = normalize(join(root, path));
  if (!file.startsWith(root + sep) || !existsSync(file) || !statSync(file).isFile()) {
    res.writeHead(404, { "content-type": "text/plain" }).end(`not found: ${path}\n`);
    console.log(`404 ${path}`);
    return;
  }
  res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream", "cache-control": "no-store" });
  createReadStream(file).pipe(res);
}).listen(port, "127.0.0.1", () => console.log(`serve: ${root} on http://127.0.0.1:${port}/spike/index.html`));
