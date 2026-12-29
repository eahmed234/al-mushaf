// What a release build is refused for, besides the key and the config (lib/signing.mjs, lib/project.mjs): a tree that is not
// what was pushed, an address of the build machine in the app, or readings that are not the live site's. Each check gives the
// reasons it found; `gate` refuses on them, or with --force says each one it let through.
import { execFileSync } from "node:child_process";
import { readFileSync, readdirSync } from "node:fs";
import { join, relative } from "node:path";
import { isDeepStrictEqual } from "node:util";
import { DEFAULT_ORIGIN } from "../../../web/src/store.ts";
import { DATA_SCHEMA, dataPath, indexFiles } from "../../../web/src/readings.ts";
import { localAddress } from "./project.mjs";

/** `status`: `git status --porcelain`; `branches`: `git branch -r --contains HEAD`. */
export function gitProblems({ status, branches }) {
  const out = [], changed = status.split("\n").filter(Boolean);
  if (changed.length) out.push(`the tree is not clean (${changed.length}: ${changed.slice(0, 3).map((l) => l.slice(3)).join(", ")}${changed.length > 3 ? ", …" : ""})`);
  if (!branches.trim()) out.push("HEAD is on no branch of the remote: push it first");
  return out;
}
export const gitState = (cwd) => {
  const git = (...args) => execFileSync("git", args, { cwd, encoding: "utf8" });
  return { status: git("status", "--porcelain"), branches: git("branch", "-r", "--contains", "HEAD") };
};

/** The pages, scripts and config of the Android project's assets (`root`), where an address the app fetches from would be. */
export function localProblems(root) {
  const files = readdirSync(root, { recursive: true, withFileTypes: true }).filter((e) => e.isFile() && /\.(html|m?js)$|^capacitor\.config\.json$/.test(e.name))
    .map((e) => join(e.parentPath, e.name));
  if (!files.some((f) => f.endsWith(".js"))) return [`there is no script in ${root}: nothing was looked at`];
  return files.flatMap((f) => {
    const found = localAddress(readFileSync(f, "utf8"));
    return found ? [`${relative(root, f)} holds the local address ${found}`] : [];
  });
}

/** The index of the readings in the app against the live site's. `build` (the commit, date and number) is left out: the
 *  same readings have the same files whatever built them (docs/packs.md, "The version"). */
export function readingsProblems(app, live) {
  const { build: _a, ...mine } = app, { build: _b, ...theirs } = live;
  if (isDeepStrictEqual(mine, theirs)) return [];
  if (app.schema !== live.schema) return [`the app's readings are of schema ${app.schema} and the live site's of ${live.schema}`];
  const names = (i) => new Set(indexFiles(i).map((e) => e.file));
  const inApp = names(app), onSite = names(live), differ = [...onSite].filter((f) => !inApp.has(f)).length;
  return [`the app's readings are not the live site's (${differ ? `${differ} of its ${onSite.size} files are not in the app` : "the files are the same and the index is not"}): run \`npm run assets\` in web/ from what is deployed`];
}

/** `readingsProblems` of the assets at `root` against the site as it is now. A site that cannot be asked is a reason too. */
export async function liveProblems(root, { origin = DEFAULT_ORIGIN, get = fetch, schema = DATA_SCHEMA } = {}) {
  const path = `${dataPath(schema)}index.json`;
  try {
    const mine = JSON.parse(readFileSync(join(root, path), "utf8"));
    const r = await get(`${origin}/${path}`, { cache: "no-store", signal: AbortSignal.timeout(30_000) });
    if (!r.ok) return [`the live site's readings could not be compared: ${origin}/${path} answers ${r.status}`];
    return readingsProblems(mine, await r.json());
  } catch (e) {
    return [`the live site's readings could not be compared: ${e.message}`];
  }
}

export function gate(problems, force, say) {
  if (problems.length && !force) throw new Error(`release: refused:\n  ${problems.join("\n  ")}\n(--force builds all the same and says what it let through)`);
  for (const p of problems) say(`--force: not refused, though ${p}`);
  return problems;
}
