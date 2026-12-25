/**
 * The stop data as published (docs/packs.md "Stop data"; engine/src/stops.rs): `stop/v{STOP_SCHEMA}/` beside the packs,
 * its own index and files named by their sha256, as the packs' are (scripts/pack_contract.ts).
 *
 *   stop/v1/index.json                                {schema, layout, pack, bundles: {"rawi/pAAA-BBB": {file, sha256, bytes, pages}}}
 *   stop/v1/madinah15/{rawi}/{bundle}.{sha16}.json    a rāwī's stops of 8 pages (src/stops.ts `StopBundle`)
 *
 * A stop bundle is published only beside the pack page it was made against: every page's `base` must be the sha256 of
 * the published pack page's view (src/stops.ts `baseHash`), else the publish fails (`baseProblems`).
 */
import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { canonicalJSON } from "../src/pack.ts";
import { ARABIC, assertPublic, reduceCites } from "../src/publish.ts";
import { STOP_SCHEMA, type StopIndex } from "../src/stops.ts";
import { named, sha256 } from "./pack_contract.ts";

/** A built stop bundle as published: each form's and start's cites reduced to book and page (src/publish.ts `reduceCites`), compact
 *  JSON. `x`, the bundle as read, is changed. Fails on book text left in a cite, or a prose field or working note in the
 *  labels (`assertPublic`). */
export function publishStops(x: any, where: string): string {
  for (const pg of Object.values(x.pages) as any[])
    // (and the word before the page, `b`)
    for (const row of [...Object.values(pg.stops), ...(pg.b ? [pg.b[1]] : [])] as any[])
      // (a form's cites, a start's and those of a value of the word's own option are their second field; those of a new
      // start's place their third)
      for (const [f, i] of [...[...row.f, ...(row.n ?? []), ...(row.o?.[1] ?? [])].map((f: any) => [f, 1]), ...(row.r ?? []).filter(Boolean).map((r: any) => [r, 2])]) {
        f[i] = reduceCites(f[i]);
        for (const c of f[i]) if (ARABIC.test(c)) throw new Error(`${where}: a cite holds book text: ${JSON.stringify(c)}`);
      }
  for (const e of Object.values(x.ends ?? {}) as { cites: string[] }[]) {
    e.cites = reduceCites(e.cites);
    for (const c of e.cites) if (ARABIC.test(c)) throw new Error(`${where}: a cite holds book text: ${JSON.stringify(c)}`);
  }
  for (const w of (x.ways ?? []) as [unknown, unknown, unknown, string[]][]) {
    w[3] = reduceCites(w[3]);
    for (const c of w[3]) if (ARABIC.test(c)) throw new Error(`${where}: a cite holds book text: ${JSON.stringify(c)}`);
  }
  assertPublic([x.labels, x.rule_names ?? {}, x.starts ?? {}, x.by_names ?? {}, x.ends ?? {}, x.way_labels ?? {}, x.why ?? {}], where);   // (the labels are the only free text; the items are page items, as in the packs)
  return JSON.stringify(x);
}

const bases = new WeakMap<object, string>();   // (a page's stops and its madd data are both held to it)
const baseOf = (view: object): string => {
  let h = bases.get(view);
  if (!h) bases.set(view, (h = createHash("sha256").update(canonicalJSON(view)).digest("hex").slice(0, 16)));
  return h;
};
/** What is wrong between a stop bundle and the published pack bundle of the same rāwī and pages: a page with no pack
 *  page, or whose `base` is not the pack page view's hash (the stops were made against another build). */
export function baseProblems(stops: any, pack: any, where: string): string[] {
  const out: string[] = [];
  if (!pack) return [`${where}: no pack bundle for it`];
  for (const [p, pg] of Object.entries(stops.pages) as [string, any][]) {
    const pk = pack.pages[p];
    if (!pk) { out.push(`${where} page ${p}: not in the pack bundle`); continue; }
    const h = baseOf(pk.view);
    if (h !== pg.base) out.push(`${where} page ${p}: made against view ${pg.base}, the pack page's is ${h}`);
  }
  return out;
}

/** The tree under `stop/v{STOP_SCHEMA}/`: the published bundles (`{"rawi/pAAA-BBB": text}`) named by content, and
 *  the index. Fails if a bundle's schema is not STOP_SCHEMA. `parse`: as in `packTree`. */
export function stopTree(layout: string, packSchema: number, bundles: Record<string, string>, parse: (text: string) => any = JSON.parse): { index: StopIndex; files: Map<string, string> } {
  const index: StopIndex = { schema: STOP_SCHEMA, layout, pack: packSchema, bundles: {} };
  const files = new Map<string, string>();
  for (const key of Object.keys(bundles).sort()) {
    const text = bundles[key];
    const b = parse(text);
    if (b.schema !== STOP_SCHEMA) throw new Error(`stop bundle ${key}: schema ${b.schema}, publishing ${STOP_SCHEMA}`);
    if (b.pack !== packSchema) throw new Error(`stop bundle ${key}: made against pack schema ${b.pack}, publishing ${packSchema}`);
    if (b.layout !== layout) throw new Error(`stop bundle ${key}: of ${b.layout}, publishing ${layout}`);
    const pages = Object.keys(b.pages).map(Number).sort((x, y) => x - y);
    const f = named(`${layout}/${key}`, text);
    index.bundles[key] = { ...f, pages: [pages[0], pages[pages.length - 1]] };
    files.set(f.file, text);
  }
  return { index, files };
}

/** What is wrong with a published `stop/v{N}/` folder: the index's schema not N, a listed file missing or not its
 *  bytes and sha256, a bundle whose rāwī or name differ from its entry, a file the index does not list. `rawi`: of the
 *  listed files only that rāwī's are read, as in `packTreeProblems`. */
export function stopTreeProblems(dir: string, rawi?: string): string[] {
  const out: string[] = [];
  const v = /(?:^|[\\/])v(\d+)[\\/]?$/.exec(dir);
  if (!v) return [`${dir}: not a stop/v{schema} folder`];
  const idxFile = join(dir, "index.json");
  if (!existsSync(idxFile)) return [`${idxFile}: missing`];
  const index: StopIndex = JSON.parse(readFileSync(idxFile, "utf8"));
  if (index.schema !== +v[1]) out.push(`index.json: schema ${index.schema} in v${v[1]}/`);
  const listed = new Set<string>();
  for (const [key, e] of Object.entries(index.bundles)) {
    listed.add(e.file);
    const [of, bundle] = key.split("/");
    if (rawi !== undefined && of !== rawi) continue;
    const f = join(dir, e.file);
    if (!existsSync(f)) { out.push(`${key}: ${e.file} missing`); continue; }
    const bytes = readFileSync(f);
    if (bytes.length !== e.bytes) out.push(`${key}: ${e.file} is ${bytes.length} bytes, the index says ${e.bytes}`);
    if (sha256(bytes) !== e.sha256) out.push(`${key}: ${e.file} sha256 is not the index's`);
    if (!e.file.includes(`.${e.sha256.slice(0, 16)}.json`)) out.push(`${key}: ${e.file} is not named by its sha256`);
    const b = JSON.parse(bytes.toString("utf8"));
    if (b.rawi !== of || b.bundle !== bundle || b.schema !== index.schema) out.push(`${key}: the file is ${b.rawi}/${b.bundle} schema ${b.schema}`);
    if (b.layout !== index.layout) out.push(`${key}: the file is of ${b.layout}, the index of ${index.layout}`);
  }
  const walk = (d: string): string[] => readdirSync(d).flatMap((n) => statSync(join(d, n)).isDirectory() ? walk(join(d, n)) : [join(d, n)]);
  for (const f of walk(dir)) {
    const r = relative(dir, f).split("\\").join("/");
    if (r !== "index.json" && !listed.has(r)) out.push(`${r}: not in the index`);
  }
  return out;
}

/** Cloudflare Pages `_headers` lines for the stop files: named by content, cached for good; the index is left to the
 *  default (revalidated). `base`: the layout's prefix (site_files.ts `baseOf`). */
export function stopHeaders(layout: string, base = ""): string {
  return `${base}/stop/v${STOP_SCHEMA}/${layout}/*\n  Cache-Control: public, max-age=31536000, immutable\n`;
}
