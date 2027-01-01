/** The files of the site that are not readings: what Cloudflare Pages is told (`_headers`), what it serves for a path the
 *  site does not have (`404.html`), what a search engine is told (`sitemap.xml`, `robots.txt`), the build stamp in the
 *  readings' index, and the page layouts site.json lists. `npm run assets` (assets.mjs) writes the cache headers and the 404
 *  page into web/public/, which is not in git; the web build (vite.config.ts) adds the rest of the headers, whose script
 *  hashes are of the pages it has just made, and writes the sitemap, robots.txt and the 404 page with the site's face. */
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { cpSync, existsSync } from "node:fs";
import { join } from "node:path";
import { MARK, MARK_BOX } from "../src/mark.ts";
import { NAME, NAME_AR, SITE } from "../src/name.ts";
import { dataPath } from "../src/readings.ts";
import { DEFAULT_ORIGIN } from "../src/store.ts";
import type { BuildStamp } from "../src/pack.ts";

const FOREVER = "  Cache-Control: public, max-age=31536000, immutable\n";

/** What does not change under its URL, so a browser may keep it for good:
 *  - `/assets/*`: Vite's output, every name carries the hash of its content;
 *  - `/hb-madina.otf`: the font, 2.4 MB, requested as `hb-madina.otf?v={hash}` (vite.config.ts `__FONT_V__`), so a new
 *    font is a new URL;
 *  - `/indopak.otf`: the IndoPak script's font, likewise (`__FONT_IP_V__`);
 *  - `/landing/*.svg` and `.png`: the landing page's pictures (scripts/landing.ts), named by their content; `pictures.json` beside them
 *    is not. (A rule takes one `*`.) */
export function assetHeaders(): string {
  return `/assets/*\n${FOREVER}/hb-madina.otf\n${FOREVER}/indopak.otf\n${FOREVER}/landing/*.svg\n${FOREVER}/landing/*.png\n${FOREVER}`;
}

/** The page that no link leads to and no search engine is to list: where the books differ, /decisions/ (web/decisions.html). */
export function unlistedHeaders(): string {
  return "/decisions/*\n  X-Robots-Tag: noindex\n";
}

/** The `'sha256-…'` of each script written out in a page (what has no `src`): what the content security policy lets run. */
export function scriptHashes(html: string): string[] {
  const out: string[] = [];
  for (const m of html.replace(/<!--[\s\S]*?-->/g, "").matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)) {
    const [, attrs, body] = m, type = /\btype="([^"]*)"/.exec(attrs)?.[1];
    if (/\bsrc=/.test(attrs) || (type && type !== "module" && type !== "text/javascript")) continue;
    out.push(`'sha256-${createHash("sha256").update(body, "utf8").digest("base64")}'`);
  }
  return out;
}

/** Where an app, at its own origin, reads from the site: the readings (src/store.ts, src/source.ts), and `/pack/`, where an
 *  older app asks and has to be able to read that nothing is there. */
export const APPS_READ = ["/data/*", "/pack/*"] as const;

/** What the site asks of a browser, on every answer. `scripts`: the hashes of the pages' own scripts (`scriptHashes`).
 *  Everything a page loads is the site's own (the readings too: src/source.ts); the shaper is WebAssembly; a page's styles are
 *  written in it. No other site may put it in a frame or keep a hand on its window. Of the browser's features the pages use
 *  the share sheet, the wake lock and writing to the clipboard (src/send.ts, src/wake.ts, src/reader/card.ts), and the others named
 *  are refused. The share sheet's feature is not named: a browser with no share sheet calls the name unknown, and left
 *  unnamed it is the site's own already. The apps read these files from another origin: none of this is asked of a `fetch`.
 *  Cloudflare Pages lets any site read every answer (`Access-Control-Allow-Origin: *`): that is taken away (`!`), and given
 *  back where the apps fetch (`APPS_READ`), in that order, since the rules apply as they are written. */
export function securityHeaders(scripts: readonly string[]): string {
  const policy = [
    "default-src 'self'",
    ["script-src 'self' 'wasm-unsafe-eval'", ...new Set(scripts)].join(" "),
    "style-src 'self' 'unsafe-inline'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
  const refused = ["accelerometer", "autoplay", "camera", "display-capture", "encrypted-media", "fullscreen", "geolocation", "gyroscope", "magnetometer",
    "microphone", "midi", "payment", "picture-in-picture", "publickey-credentials-get", "serial", "usb", "xr-spatial-tracking"];
  const features = [...refused.map((f) => `${f}=()`), ...["clipboard-write", "screen-wake-lock"].map((f) => `${f}=(self)`)].join(", ");
  const apps = APPS_READ.map((p) => `${p}\n  Access-Control-Allow-Origin: *\n`).join("");
  return `/*\n  ! Access-Control-Allow-Origin\n  Content-Security-Policy: ${policy}\n  X-Frame-Options: DENY\n  Permissions-Policy: ${features}\n  Cross-Origin-Opener-Policy: same-origin\n${apps}`;
}

/** The same files are published at the address Cloudflare gives the project, and at one for each preview (the apps read there:
 *  src/store.ts): no search engine is to list the copy. A header alone, so that what the apps fetch there is as it was. */
export function copyHeaders(origin: string = DEFAULT_ORIGIN): string {
  const host = new URL(origin).host;
  return [host, `:version.${host}`].map((h) => `https://${h}/*\n  X-Robots-Tag: noindex\n`).join("");
}

/** The site's public pages, for a search engine: `pages`, their addresses. */
export const sitemap = (pages: readonly string[]): string =>
  `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${pages.map((p) => `<url><loc>${SITE}${p}</loc></url>\n`).join("")}</urlset>\n`;
export const robots = (): string => `User-agent: *\nAllow: /\n\nSitemap: ${SITE}/sitemap.xml\n`;

/** What the app's page (/read/) needs before it can draw and would only ask for after its script has run: the Madinah font, by
 *  the address src/reader/book.ts asks for it, and the shaper's WebAssembly, by the name the build gave it (`files`: the built files'). */
export function preloads(files: readonly string[], font: string): string[] {
  const wasm = files.find((f) => /^assets\/harfbuzz-[\w-]+\.wasm$/.test(f));
  if (!wasm || !/^[0-9a-f]{12}$/.test(font)) throw new Error(`the app's page has nothing to preload: wasm ${wasm}, font ${font}`);
  return [`/hb-madina.otf?v=${font}`, `/${wasm}`];
}

/** What of a layout's data file the app reads, by the file: the rest is the notes of how it was made, which no bundle is to carry. */
export const APP_FIELDS: Readonly<Record<string, readonly string[]>> = {
  "pause_darussalam16.json": ["words", "ends", "signs"],
  "pause_indopak13.json": ["words", "ends", "hafs_only"],
  "sajdahs.json": ["counts", "lines", "no_line"],
};
export function pickFields(json: string, fields: readonly string[]): string {
  const data = JSON.parse(json) as Record<string, unknown>;
  const missing = fields.filter((f) => !Object.hasOwn(data, f));
  if (missing.length) throw new Error(`no ${missing.join(", ")} in the data`);
  return JSON.stringify(Object.fromEntries(fields.map((f) => [f, data[f]])));
}

/** The page layouts the site serves, the default first (engine/src/layout.rs `LAYOUTS`). The default's files are at the
 *  root (built into build/); another's are the same ones under /{id}/ (built into build/{id}/). The readings (data/), the icons,
 *  the manifest and the 404 page are at the root once. */
export const LAYOUTS = ["madinah15", "indopak13", "indopak16", "indopak15"] as const;
export const baseOf = (id: string): string => (id === LAYOUTS[0] ? "" : `/${id}`);

/** A layout as site.json lists it (`layouts`): the prefix of its files, its first and last page as the print numbers
 *  them, and the lines of a full page. */
export interface SiteLayout { id: string; base: string; first: number; last: number; rows: number }

/** A layout's entry, its first and last page from the pack index that was built and its rows from data/layout/{id}.json
 *  (the most lines a page has). Fails where that file is of another layout, or the packs do not have its pages. */
export function siteLayout(id: string, bundles: Record<string, { pages: number[] }>, file: { layout: string; pages: { page: number; lines: unknown[] }[] }): SiteLayout {
  if (file.layout !== id) throw new Error(`data/layout/${id}.json is the layout ${file.layout}`);
  const built = Object.values(bundles).flatMap((b) => b.pages);
  const first = Math.min(...built), last = Math.max(...built);
  const own = [file.pages[0]?.page, file.pages[file.pages.length - 1]?.page];
  if (first !== own[0] || last !== own[1]) throw new Error(`the packs of ${id} are pages ${first}-${last}, data/layout/${id}.json has ${own[0]}-${own[1]}`);
  return { id, base: baseOf(id), first, last, rows: Math.max(...file.pages.map((p) => p.lines.length)) };
}

/** The credit a layout owes the data its line breaks were first drafted from (`source.first_draft` in its data file), published
 *  as {base}/CREDIT.txt beside its site.json; null for a layout with no such draft. Fails where a part of it is missing. */
export function layoutCredit(file: { layout: string; source?: { first_draft?: Record<string, string> } }): string | null {
  const d = file.source?.first_draft;
  if (!d) return null;
  for (const k of ["what", "by", "address", "licence", "changed"]) if (!d[k]) throw new Error(`data/layout/${file.layout}.json: the first draft has no ${k}`);
  return `The line breaks of these pages (${file.layout}) are based on ${d.what}\nby ${d.by}\n${d.address}\nLicence: ${d.licence}\nChanged: ${d.changed}.\n`;
}

/** What is wrong with the juzʾ each page begins in (`juz[page - 1]`): not every page from `first` to `last` has one, they
 *  do not run 1 to 30 without a step back or a gap, or a page before `first` (which the layout has not) has one. */
export function juzProblems(juz: readonly unknown[], first: number, last: number): string[] {
  const out: string[] = [];
  if (juz.length !== last) out.push(`${juz.length} entries for the pages up to ${last}`);
  for (let i = 0; i < Math.min(first - 1, juz.length); i++) if (juz[i] !== null) out.push(`page ${i + 1}, which the layout has not, is in juzʾ ${juz[i]}`);
  // (a loop, not .some: a page with no view is a hole .some would skip)
  for (let i = first - 1; i < last; i++) {
    const j = juz[i] as number, was = i === first - 1 ? null : (juz[i - 1] as number);
    if (!Number.isInteger(j) || (was === null ? j !== 1 : j < was || j > was + 1)) out.push(`page ${i + 1} is in juzʾ ${j}, after ${was}`);
  }
  if (juz[last - 1] !== 30) out.push(`the last page is in juzʾ ${juz[last - 1]}, not 30`);
  return out;
}

/** What is wrong with the site.json files the app is built of (`sites`: by layout id, null where there is none): the app ships
 *  every layout, so each has its own file, which names it and lists them all. */
export function appSiteProblems(sites: Readonly<Record<string, { layout?: string; layouts?: Partial<SiteLayout>[] } | null>>): string[] {
  return LAYOUTS.flatMap((id) => {
    const s = sites[id], where = `${baseOf(id).slice(1) || "."}/site.json`;
    if (!s) return [`${where} is missing: the app ships ${LAYOUTS.join(" and ")}`];
    const listed = (s.layouts ?? []).map((l) => `${l.id}@${l.base}`).join(", "), all = LAYOUTS.map((l) => `${l}@${baseOf(l)}`).join(", ");
    return [...(s.layout === id ? [] : [`${where} is of the layout ${s.layout}, not ${id}`]), ...(listed === all ? [] : [`${where} lists ${listed || "no layout"}, not ${all}`])];
  });
}

/** What Pages serves, with status 404, for a path the site does not have. Without a top-level 404.html it answers 200
 *  with the app's own page, so a missing reading file reads as a JSON error and a retired schema as a bad file. No script, and
 *  nothing it needs from the site but, where `face` is given (the web build), the face of its Latin letters: the page must stay
 *  what it is, a plain answer, when the app itself is what failed to load. In both languages, since any address may be asked.
 *  Its colours are tokens.css's, said again (test/site_files.test.ts). */
export function notFoundPage(face: string | null = null): string {
  const [x0, y0, x1, y1] = MARK_BOX;
  const links = (lang: "en" | "ar") => (lang === "en"
    ? `<p class="ways"><a class="go" href="/read/">Open the muṣḥaf</a><a href="/?home">Front page</a></p>`
    : `<p class="ways"><a class="go" href="/read/">افتح المصحف</a><a href="/ar/">الصفحة الرئيسة</a></p>`);
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Not found · ${NAME}</title>
<link rel="icon" href="/favicon.ico" sizes="32x32">
<style>
${face ? `@font-face{font-family:"Commissioner";src:url("${face}") format("woff2");font-weight:100 900;font-display:swap}\n` : ""}:root{--ink:#141211;--mute:#5b5854;--line:#dcdad6;--page:#FFFFFF;--on:#FFFFFF;--madder:#7d1128;color-scheme:light}
@media (prefers-color-scheme:dark){:root{--ink:#e9e6df;--mute:#aaa59d;--line:#35322e;--page:#171614;--on:#171614;--madder:#a82e47;color-scheme:dark}}
body{margin:0;display:grid;place-items:center;min-height:100vh;background:var(--page);color:var(--ink);font:16px/1.5 Commissioner,system-ui,sans-serif;text-align:center}
main{max-width:30em;padding:40px 24px}
svg{width:56px;height:56px;color:var(--madder)}
.nm{margin:8px 0 0;font-size:20px;font-weight:600}
h1,h2{margin:32px 0 0;font-size:30px;font-weight:600;line-height:1.2}
h2{border-top:1px solid var(--line);padding-top:32px;line-height:1.5}
p{margin:12px 0 0;color:var(--mute)}
.ways{display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:8px 24px;margin-top:20px}
a{display:inline-flex;align-items:center;min-height:44px;color:var(--ink);font-weight:500;text-decoration:underline;text-underline-offset:4px}
a.go{padding:0 24px;border-radius:12px;border:1.5px solid var(--ink);background:var(--ink);color:var(--on);font-weight:600;text-decoration:none}
a:focus-visible{outline:2px solid var(--ink);outline-offset:3px}
@media (hover:hover){a:not(.go):hover{text-decoration-thickness:2px}a.go:hover{opacity:.85}}
</style>
</head>
<body>
<main>
<svg viewBox="${x0 - 1} ${y0 - 1} ${x1 - x0 + 2} ${y1 - y0 + 2}" aria-hidden="true"><path fill="currentColor" fill-rule="evenodd" d="${MARK}"/></svg>
<p class="nm">${NAME} · <span lang="ar" dir="rtl">${NAME_AR}</span></p>
<h1>Not found</h1>
<p>There is nothing at this address.</p>
${links("en")}
<div lang="ar" dir="rtl">
<h2>الصفحة غير موجودة</h2>
<p>ليس في هذا العنوان شيء.</p>
${links("ar")}
</div>
</main>
</body>
</html>
`;
}

/** The inputs a published reading depends on; edits to any of them make the stamp `dirty`. */
/** The app's seed, copied from a built site's public folder into the app build: the twenty's tree alone. The app reads the
 *  readings beside them from the site, and a device without them on stores nothing of them (docs/packs.md). */
export function copySeed(pub: string, out: string): void {
  const from = join(pub, dataPath());
  if (!existsSync(from)) throw new Error(`web/public/${dataPath()} is missing: run npm run assets first`);
  cpSync(from, join(out, dataPath()), { recursive: true });
}

export const STAMP_INPUTS = ["data", "mushaf_model", "mushaf_core", "render", "web/src", "web/scripts", "web/index.html", "web/landing.html", "web/about.html", "web/privacy.html", "web/decisions.html"];

type Run = (args: string[]) => { status: number | null; stdout: string };
const git = (repo: string): Run => (args) => {
  const r = spawnSync("git", args, { cwd: repo, encoding: "utf8" });
  return { status: r.status, stdout: r.stdout ?? "" };
};

/** The commit and the day (UTC) this publish was made from. `commit` is "unknown" outside a git checkout. */
export function buildStamp(repo: string, run: Run = git(repo), now: Date = new Date()): BuildStamp {
  const head = run(["rev-parse", "--short=10", "HEAD"]);
  const commit = head.status === 0 ? head.stdout.trim() : "unknown";
  const st = run(["status", "--porcelain", "--untracked-files=no", "--", ...STAMP_INPUTS]);
  const dirty = st.status === 0 && st.stdout.trim() !== "";
  return { commit, date: now.toISOString().slice(0, 10), ...(dirty ? { dirty: true as const } : {}) };
}
