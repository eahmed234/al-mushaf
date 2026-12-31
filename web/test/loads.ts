/**
 * What the corpus checks load and read, for corpus.test.ts, which holds each unit's code key (corpus.ts `codeFiles`) to it. Run by
 * itself (`node test/loads.ts`) it checks one item of each kind of every unit in this thread and prints JSON: by unit, the files of
 * the repository that node loaded as modules for it or that were read for it.
 *
 * A module is loaded once however many units run it, so node is asked who imports whom, and a unit's modules are those reached
 * from what runs any unit (corpus.ts `ENTRIES`) and from the unit's own. The same for a file read once and kept: it is every
 * unit's that has the module that read it, besides the unit's that was being checked.
 */
import fs from "node:fs";
import { registerHooks, syncBuiltinESMExports } from "node:module";
import { relative } from "node:path";
import { fileURLToPath } from "node:url";

const REPO = fileURLToPath(new URL("../../", import.meta.url));
const inRepo = (f: unknown): string | null => {
  const path = f instanceof URL || String(f).startsWith("file:") ? fileURLToPath(f as string) : String(f), rel = relative(REPO, path);
  return path.startsWith("/") && !rel.startsWith("..") ? rel : null;
};
/** By module, those it imports and the files read in it; by unit, the files read while it was checked. */
const imports = new Map<string, Set<string>>(), reads: typeof imports = new Map(), during: typeof imports = new Map();
const put = (m: Map<string, Set<string>>, k: string, v: string) => m.set(k, (m.get(k) ?? new Set()).add(v));
let at = "";
const SELF = relative(REPO, import.meta.filename);
function note(f: unknown): void {
  const rel = inRepo(f);
  if (rel === null) return;
  if (at) put(during, at, rel);
  for (const [, url] of (new Error().stack ?? "").matchAll(/(file:\/\/[^\s)]+?):\d+:\d+/g)) {
    const by = inRepo(url);
    if (by && by !== SELF) { put(reads, by, rel); break; }
  }
}
registerHooks({
  resolve: (what, context, next) => {
    const r = next(what, context), by = context.parentURL?.startsWith("file:") ? inRepo(context.parentURL) : null, of = r.url.startsWith("file:") ? inRepo(r.url.split("?")[0]) : null;
    if (by && of) put(imports, by, of);
    return r;
  },
});
for (const [on, name] of [[fs, "readFileSync"], [fs, "readFile"], [fs, "openSync"], [fs, "createReadStream"], [fs.promises, "readFile"], [fs.promises, "open"]] as [any, string][]) {
  const real = on[name];
  on[name] = function (this: unknown, f: unknown, ...rest: unknown[]) { note(f); return real.call(this, f, ...rest); };
}
syncBuiltinESMExports();

const { ENTRIES } = await import("./corpus.ts");
const { loadUnit, runJob, UNITS, unitFile } = await import("./corpus_units.ts");
const { allRuwat } = await import("../scripts/madd_collisions.ts");
const ruwat = new Set(allRuwat());
/** An item's id without its rāwī, page and numbers. */
const kind = (id: string) => id.replace(/_p\d{3}$/, "").split("|").filter((x) => !ruwat.has(x) && !/^[\d,]+$/.test(x)).join("|");
for (const id of Object.keys(UNITS)) {
  const unit = await loadUnit(id);
  at = id;
  const kinds = new Map(unit.items().map((x) => [kind(x), x]));
  for (const r of await runJob({ unit: id, items: [...kinds.values()].map((x) => ({ id: x })) })) if (r.fail) throw new Error(`${id}, ${r.id}: ${r.fail.join("; ")}`);
  at = "";
}
// (the list of the units loads each by the path it makes: no import of its own)
const list = relative(REPO, fileURLToPath(new URL("./corpus_units.ts", import.meta.url)));
for (const id of Object.keys(UNITS)) imports.get(list)!.delete(inRepo(unitFile(id))!);
const usedBy = (id: string): string[] => {
  const seen = new Set<string>(), todo = [...ENTRIES, unitFile(id)].map((f) => inRepo(f)!);
  for (let f = todo.pop(); f !== undefined; f = todo.pop()) if (!seen.has(f)) { seen.add(f); todo.push(...imports.get(f) ?? []); }
  return [...new Set([...seen, ...[...seen].flatMap((f) => [...reads.get(f) ?? []]), ...during.get(id) ?? []])].sort();
};
console.log(JSON.stringify(Object.fromEntries(Object.keys(UNITS).map((id) => [id, usedBy(id)]))));
