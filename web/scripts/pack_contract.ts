/**
 * The pack contract (docs/packs.md): what the assets script publishes under `pack/v{schema}/` for the site and the
 * apps, and the check that the published tree is what its index says.
 *
 *   pack/v5/index.json                                   the index, fetched first (src/pack.ts `PackIndex`)
 *   (each other page layout has the same tree under its own prefix, /indopak13/pack/v5/...: site_files.ts `LAYOUTS`)
 *   pack/v5/madinah15/{rawi}/{bundle}.{sha16}.json        8 pages of page packs (engine/src/pack.rs)
 *   pack/v5/options/{rawi}.{sha16}.json                   the options catalogue (src/publish.ts `slimCatalogue`)
 *
 * A file's name carries the first 16 hex digits of the sha256 of its bytes, and the index gives the whole sha256: a
 * file whose content is unchanged keeps its name and hash from one build to the next, whatever else changed. The
 * build's own `hash` (of the pages as built, engine/src/build.rs) is dropped before hashing: it covers what is cut
 * before publishing, so it would make an unchanged bundle look changed.
 */
import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import type { IndexFile, PackIndex } from "../src/pack.ts";
import { assertNoBookText, reduceCite } from "../src/publish.ts";

export const sha256 = (b: string | Uint8Array) => createHash("sha256").update(b).digest("hex");
const bytesOf = (s: string) => Buffer.byteLength(s, "utf8");

/** A file named by its content: `{stem}.{first 16 hex digits of the sha256}.json`. */
export function named(stem: string, text: string): IndexFile {
  const h = sha256(text);
  return { file: `${stem}.${h.slice(0, 16)}.json`, sha256: h, bytes: bytesOf(text) };
}

/** A built bundle (build/pack/madinah15/{rawi}/{bundle}.json) as published: the build's `hash` dropped,
 *  constraint cites reduced to book and page (the resolver reads no cite), compact JSON. `x`, the bundle as read, is
 *  changed. Fails on book text. */
export function publishBundle(x: any, where: string): string {
  delete x.hash;
  for (const p of Object.values(x.pages) as any[])
    for (const c of p.constraints) if (c.cite) c.cite = String(c.cite).split(/;\s*/).map(reduceCite).join("; ");
  assertNoBookText(x, where);
  return JSON.stringify(x);
}

export interface Published { index: PackIndex; files: Map<string, string> }

/** The tree under `pack/v{schema}/`: published bundles (`{"rawi/pAAA-BBB": text}`) and catalogues (`{rawi: text}`)
 *  named by content, and the index. Fails if a file's schema is not `schema`. `parse` reads a text: a caller that holds the
 *  texts as objects too gives its own, and none is parsed again. */
export function packTree(schema: number, layout: string, bundles: Record<string, string>, options: Record<string, string>,
  parse: (text: string) => any = JSON.parse): Published {
  const index: PackIndex = { schema, layout, bundles: {}, options: {} };
  const files = new Map<string, string>();
  for (const key of Object.keys(bundles).sort()) {
    const text = bundles[key];
    const b = parse(text);
    if (b.schema !== schema) throw new Error(`bundle ${key}: schema ${b.schema}, publishing ${schema}`);
    if (b.layout !== layout) throw new Error(`bundle ${key}: a pack of ${b.layout}, publishing ${layout}`);
    const pages = Object.keys(b.pages).map(Number).sort((x, y) => x - y);
    const f = named(`${layout}/${key}`, text);
    index.bundles[key] = { ...f, pages: [pages[0], pages[pages.length - 1]] };
    files.set(f.file, text);
  }
  for (const rawi of Object.keys(options).sort()) {
    const text = options[rawi];
    if (JSON.parse(text).schema !== schema) throw new Error(`options ${rawi}: schema ${JSON.parse(text).schema}, publishing ${schema}`);
    const f = named(`options/${rawi}`, text);
    index.options[rawi] = f;
    files.set(f.file, text);
  }
  return { index, files };
}

/** What is wrong with a published `pack/v{N}/` folder: the index's schema not N, a listed file missing or not its
 *  bytes and sha256, a bundle whose own schema, rāwī, name or pages differ from its entry, a file the index does
 *  not list. Empty when the tree is the index. `rawi`: of the listed files only that rāwī's are read (a thread's share of
 *  the check, scripts/publish_rawi.ts); a file not listed is always looked for. */
export function packTreeProblems(dir: string, rawi?: string): string[] {
  const out: string[] = [];
  const v = /(?:^|[\\/])v(\d+)[\\/]?$/.exec(dir);
  if (!v) return [`${dir}: not a pack/v{schema} folder`];
  const idxFile = join(dir, "index.json");
  if (!existsSync(idxFile)) return [`${idxFile}: missing`];
  const index: PackIndex = JSON.parse(readFileSync(idxFile, "utf8"));
  if (index.schema !== +v[1]) out.push(`index.json: schema ${index.schema} in v${v[1]}/`);
  const listed = new Set<string>();
  const check = (what: string, e: IndexFile) => {
    listed.add(e.file);
    const f = join(dir, e.file);
    if (!existsSync(f)) { out.push(`${what}: ${e.file} missing`); return null; }
    const bytes = readFileSync(f);
    if (bytes.length !== e.bytes) out.push(`${what}: ${e.file} is ${bytes.length} bytes, the index says ${e.bytes}`);
    if (sha256(bytes) !== e.sha256) out.push(`${what}: ${e.file} sha256 is not the index's`);
    if (!e.file.includes(`.${e.sha256.slice(0, 16)}.json`)) out.push(`${what}: ${e.file} is not named by its sha256`);
    return JSON.parse(bytes.toString("utf8"));
  };
  for (const [key, e] of Object.entries(index.bundles)) {
    const [of, bundle] = key.split("/");
    if (rawi !== undefined && of !== rawi) { listed.add(e.file); continue; }
    const b = check(key, e);
    if (!b) continue;
    if (b.schema !== index.schema || b.rawi !== of || b.bundle !== bundle) out.push(`${key}: the file is ${b.rawi}/${b.bundle} schema ${b.schema}`);
    if (b.layout !== index.layout) out.push(`${key}: the file is of ${b.layout}, the index of ${index.layout}`);
    const ps = Object.keys(b.pages).map(Number).sort((x, y) => x - y);
    if (ps[0] !== e.pages[0] || ps[ps.length - 1] !== e.pages[1] || ps.length !== e.pages[1] - e.pages[0] + 1)
      out.push(`${key}: pages ${ps[0]}-${ps[ps.length - 1]} (${ps.length}), the index says ${e.pages.join("-")}`);
  }
  for (const [of, e] of Object.entries(index.options)) {
    if (rawi !== undefined && of !== rawi) { listed.add(e.file); continue; }
    const c = check(`options ${of}`, e);
    if (c && (c.rawi !== of || c.schema !== index.schema)) out.push(`options ${of}: the file is ${c.rawi} schema ${c.schema}`);
  }
  const walk = (d: string): string[] => readdirSync(d).flatMap((n) => statSync(join(d, n)).isDirectory() ? walk(join(d, n)) : [join(d, n)]);
  for (const f of walk(dir)) {
    const r = relative(dir, f).split("\\").join("/");
    if (r !== "index.json" && !listed.has(r)) out.push(`${r}: not in the index`);
  }
  return out;
}

/** Cloudflare Pages `_headers`: a file named by its content never changes, so it may be cached for good; the index is
 *  left to the default (revalidated on every request). `base`: the layout's prefix (site_files.ts `baseOf`). */
export function cacheHeaders(schema: number, layout: string, base = ""): string {
  const forever = "  Cache-Control: public, max-age=31536000, immutable\n";
  return `${base}/pack/v${schema}/${layout}/*\n${forever}${base}/pack/v${schema}/options/*\n${forever}`;
}
