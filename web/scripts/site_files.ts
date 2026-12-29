/** The files of the site that are not readings: what Cloudflare Pages is told (`_headers`), what it serves for a path the
 *  site does not have (`404.html`), the build stamp in the readings' index, and the page layouts site.json lists. `npm run
 *  assets` (assets.mjs) writes them into web/public/, which is not in git: this file is where they are kept. */
import { spawnSync } from "node:child_process";
import { cpSync, existsSync } from "node:fs";
import { join } from "node:path";
import { dataPath } from "../src/readings.ts";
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
 *  with the app's own page, so a missing reading file reads as a JSON error and a retired schema as a bad file. No script:
 *  the page must stay what it is, a plain answer, when the app itself is what failed to load. */
export function notFoundPage(): string {
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Not found · Wujūh</title>
<style>body{margin:0;display:grid;place-items:center;min-height:100vh;background:#fff;color:#141211;font:16px/1.5 system-ui,sans-serif}
main{max-width:30em;padding:24px}a{color:inherit}
@media (prefers-color-scheme:dark){body{background:#171614;color:#e9e6df}}</style>
</head>
<body>
<main>
<h1>Not found</h1>
<p>There is nothing at this address.</p>
<p><a href="/read/">Open Wujūh</a></p>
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

export const STAMP_INPUTS = ["data", "mushaf_model", "mushaf_core", "render", "web/src", "web/scripts", "web/index.html", "web/landing.html", "web/about.html", "web/decisions.html"];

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
