/** The version of the published readings, MAJOR.MINOR.PATCH (docs/packs.md, "The version"), worked out by the deploy from what
 *  it is about to publish and what is live (.github/workflows/ci.yml): nobody writes a number by hand.
 *    MAJOR  the schema: an app reads its own and no other
 *    MINOR  a file of the words, the stops or the options changed: what is read, or what may be chosen, may be another
 *    PATCH  only the page layouts, the verses of the poems, the search or the index itself changed
 *  `node scripts/readings_version.ts INDEX LIVE` writes it into INDEX (`build.version`) and tells the workflow the tag. */
import { appendFileSync, existsSync, readFileSync, realpathSync, writeFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { pathToFileURL } from "node:url";
import type { DataIndex } from "../src/readings.ts";

type Version = [major: number, minor: number, patch: number];
export const TAG = "data-v";

const parsed = (s: string | undefined): Version | null => {
  const m = /^(\d+)\.(\d+)\.(\d+)$/.exec(s ?? "");
  return m && [+m[1], +m[2], +m[3]];
};
const later = (a: Version, b: Version) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2];

const bare = (i: DataIndex) => JSON.stringify({ ...i, build: undefined });
/** The files that say what is read and what may be chosen. */
const readings = (i: DataIndex) => JSON.stringify([
  i.parts.map((p) => [p.text.file, p.stop.file]),
  Object.entries(i.layouts).map(([id, l]) => [id, Object.entries(l.options).map(([rawi, f]) => [rawi, f.file])]),
]);

/** What `built` is published as. `live`: the index the site has, null where it could not be read (then the change is taken for
 *  one of the readings); `tags`: every tag of the repository. A number that was ever used is not used for other files. */
export function nextVersion(built: DataIndex, live: DataIndex | null, tags: readonly string[]): { version: string; tag: string | null } {
  const used = tags.flatMap((t) => (t.startsWith(TAG) ? [parsed(t.slice(TAG.length))] : [])).filter((v): v is Version => !!v && v[0] === built.schema);
  const said = live?.schema === built.schema ? parsed(live.build?.version) : null;
  const last = [...used, ...(said ? [said] : [])].sort(later).pop();
  let v: Version;
  if (!last) v = [built.schema, 0, 0];
  else if (live && said && bare(live) === bare(built)) v = said;   // the same files keep their number
  else v = live && readings(live) === readings(built) ? [last[0], last[1], last[2] + 1] : [last[0], last[1] + 1, 0];
  const version = v.join("."), tag = TAG + version;
  return { version, tag: tags.includes(tag) ? null : tag };
}

const read = (file: string): DataIndex | null => {
  try {
    const i = JSON.parse(readFileSync(file, "utf8")) as DataIndex;
    return Array.isArray(i.parts) ? i : null;
  } catch { return null; }   // (no file, or the web page that answers in a missing file's place)
};

export function stamp(file: string, liveFile: string, tags: readonly string[]): { version: string; tag: string | null } {
  const built = read(file);
  if (!built?.build) throw new Error(`${file} is no stamped index of the readings`);
  const next = nextVersion(built, existsSync(liveFile) ? read(liveFile) : null, tags);
  writeFileSync(file, JSON.stringify({ ...built, build: { ...built.build, version: next.version } }));
  return next;
}

if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
  const [file, live] = process.argv.slice(2);
  if (!file || !live) throw new Error("usage: node scripts/readings_version.ts INDEX LIVE");
  const r = spawnSync("git", ["ls-remote", "--tags", "--refs", "origin", `${TAG}*`], { encoding: "utf8" });
  if (r.status !== 0) throw new Error(`the tags could not be read: ${r.stderr}`);
  const { version, tag } = stamp(file, live, r.stdout.split("\n").flatMap((l) => l.split("refs/tags/")[1] ?? []));
  console.log(`readings ${version}${tag ? ", new" : ", as tagged"}`);
  if (process.env.GITHUB_OUTPUT) appendFileSync(process.env.GITHUB_OUTPUT, `version=${version}\ntag=${tag ?? ""}\n`);
}
