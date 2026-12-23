/** The files of the site that are not packs: what Cloudflare Pages is told (`_headers`), what it serves for a path the
 *  site does not have (`404.html`), and the build stamp in the pack index. `npm run assets` (assets.mjs) writes all
 *  three into web/public/, which is not in git: this file is where they are kept. */
import { spawnSync } from "node:child_process";
import type { BuildStamp } from "../src/pack.ts";

const FOREVER = "  Cache-Control: public, max-age=31536000, immutable\n";

/** What does not change under its URL, so a browser may keep it for good:
 *  - `/assets/*`: Vite's output, every name carries the hash of its content;
 *  - `/hb-madina.otf`: the font, 2.4 MB, requested as `hb-madina.otf?v={hash}` (vite.config.ts `__FONT_V__`), so a new
 *    font is a new URL;
 *  - `/shawahid/*`: the verses that give the rulings, named by their content. */
export function assetHeaders(): string {
  return `/assets/*\n${FOREVER}/hb-madina.otf\n${FOREVER}/shawahid/*\n${FOREVER}`;
}

/** What Pages serves, with status 404, for a path the site does not have. Without a top-level 404.html it answers 200
 *  with the app's own page, so a missing pack file reads as a JSON error and a retired schema as a bad file. No script:
 *  the page must stay what it is, a plain answer, when the app itself is what failed to load. */
export function notFoundPage(): string {
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Not found · al-Mushaf</title>
<style>body{margin:0;display:grid;place-items:center;min-height:100vh;background:#F7F1E1;color:#2A2118;font:16px/1.5 system-ui,sans-serif}
main{max-width:30em;padding:24px}a{color:#1F5B45}</style>
</head>
<body>
<main>
<h1>Not found</h1>
<p>There is nothing at this address.</p>
<p><a href="/">Open al-Mushaf</a></p>
</main>
</body>
</html>
`;
}

/** The inputs a published reading depends on; edits to any of them make the stamp `dirty`. */
export const STAMP_INPUTS = ["data", "mushaf_model", "mushaf_core", "render", "web/src", "web/scripts", "web/index.html"];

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
