/**
 * The folders `data/v{schema}/` (the twenty) and `data/v{schema}-ways/` (the readings beside them) as published
 * (docs/packs.md; src/readings.ts `DataIndex` is the index of either): files named by their content, the check that a folder
 * is what its index says, and what Cloudflare Pages is told of them.
 *
 * A file's name carries the first 16 hex digits of the sha256 of its bytes, and the index gives the whole sha256: a file whose
 * content is unchanged keeps its name from one build to the next, whatever else changed.
 */
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { basename, dirname, join } from "node:path";
import type { IndexFile } from "../src/pack.ts";
import { dataPath, waysPath, type DataIndex } from "../src/readings.ts";
import { rawiOf } from "../src/ruwat.ts";

export const sha256 = (b: string | Uint8Array) => createHash("sha256").update(b).digest("hex");

/** A file named by its content: `{stem}.{first 16 hex digits of the sha256}.json`. */
export function named(stem: string, text: string): IndexFile {
  const h = sha256(text);
  return { file: `${stem}.${h.slice(0, 16)}.json`, sha256: h, bytes: Buffer.byteLength(text, "utf8") };
}
/** Writes a text under `dir` by its content's name; gives its entry in the index. */
export function put(dir: string, stem: string, text: string): IndexFile {
  const f = named(stem, text), to = join(dir, f.file);
  mkdirSync(dirname(to), { recursive: true });
  writeFileSync(to, text);
  return f;
}

/** The folders of the files: nothing but the index stands beside them. */
export const FOLDERS = ["text", "stop", "pages", "options", "more"] as const;

/** Every file the index names, with the name's stem it must have. */
export function filesOf(index: DataIndex): [stem: string, file: IndexFile][] {
  const nn = (n: number, w: number) => String(n).padStart(w, "0");
  return [
    ...index.parts.flatMap((p, i): [string, IndexFile][] => [[`text/${nn(i, 2)}`, p.text], [`stop/${nn(i, 2)}`, p.stop]]),
    ...Object.entries(index.layouts).flatMap(([id, l]): [string, IndexFile][] => [
      ...l.pages.map((p): [string, IndexFile] => [`pages/${id}/${nn(p.pages[0], 3)}`, p]),
      ...Object.entries(l.options).map(([rawi, f]): [string, IndexFile] => [`options/${id}/${rawi}`, f])]),
    ...Object.entries(index.more).map(([what, f]): [string, IndexFile] => [`more/${what}`, f]),
  ];
}

/** What is wrong with a published `data/v{N}/` or `data/v{N}-ways/`: an index that is missing or of another schema, a reading
 *  beside the twenty in the twenty's tree, a tree of those whose `readings` does not name its ruwāt, a layout whose files leave out
 *  a page or whose options leave out a rāwī, a listed file that is missing or not its bytes, its sha256 or its name, a file
 *  the index does not list. Empty when the folder is the index. */
export function dataTreeProblems(dir: string): string[] {
  const at = join(dir, "index.json");
  if (!existsSync(at)) return [`${at}: missing`];
  const index: DataIndex = JSON.parse(readFileSync(at, "utf8"));
  const folder = basename(dir), beside = folder === basename(waysPath(index.schema));
  if (!beside && folder !== basename(dataPath(index.schema))) return [`index.json: schema ${index.schema} in ${folder}/`];
  const out: string[] = [], listed = new Set(["index.json"]), ruwat = Object.keys(index.ruwat).sort().join(" ");
  if (!beside) {
    for (const r of Object.keys(index.ruwat)) if (rawiOf(r) !== r) out.push(`index.json: ${r} is a reading beside the twenty, in their tree`);
    if (index.readings) out.push("index.json: `readings` in the twenty's tree");
  } else {
    const named = (index.readings ?? []).map((r) => r.id).sort().join(" ");
    if (named !== ruwat) out.push(`index.json: \`readings\` names "${named}", the ruwāt are "${ruwat}"`);
  }
  for (const [id, l] of Object.entries(index.layouts)) {
    l.pages.forEach((p, i) => { if (p.pages[0] > p.pages[1] || (i && p.pages[0] !== l.pages[i - 1].pages[1] + 1)) out.push(`${id}: pages ${p.pages.join("-")} after ${l.pages[i - 1]?.pages.join("-")}`); });
    if (Object.keys(l.options).sort().join(" ") !== ruwat) out.push(`${id}: options for ${Object.keys(l.options).length} ruwāt, not the ${Object.keys(index.ruwat).length} of the index`);
  }
  for (const [stem, e] of filesOf(index)) {
    listed.add(e.file);
    if (e.file !== `${stem}.${e.sha256.slice(0, 16)}.json`) out.push(`${stem}: ${e.file} is not named by its sha256`);
    const f = join(dir, e.file);
    if (!existsSync(f)) { out.push(`${stem}: ${e.file} missing`); continue; }
    const bytes = readFileSync(f);
    if (bytes.length !== e.bytes) out.push(`${stem}: ${e.file} is ${bytes.length} bytes, the index says ${e.bytes}`);
    if (sha256(bytes) !== e.sha256) out.push(`${stem}: ${e.file} sha256 is not the index's`);
  }
  for (const e of readdirSync(dir, { recursive: true, withFileTypes: true })) {
    const f = join(e.parentPath, e.name).slice(join(dir, "/").length).split("\\").join("/");
    if (e.isFile() && !listed.has(f)) out.push(`${f}: not in the index`);
  }
  return out;
}

/** Cloudflare Pages `_headers`: a file named by its content never changes, so it may be cached for good; the index, which no
 *  rule takes, is left to the default (revalidated on every request). */
export const dataHeaders = (): string => [dataPath(), waysPath()].flatMap((at) => FOLDERS.map((d) => `/${at}${d}/*\n  Cache-Control: public, max-age=31536000, immutable\n`)).join("");
