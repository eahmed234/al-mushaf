/**
 * What the corpus checks load and read, for corpus.test.ts, which holds the code key (corpus.ts `codeFiles`) to it. Run by itself
 * (`node test/loads.ts`) it checks one item of each kind of every unit in this thread and prints JSON: the files of the
 * repository node loaded as modules or read, by the unit it was at (`modules`: before the first).
 */
import fs from "node:fs";
import { registerHooks, syncBuiltinESMExports } from "node:module";
import { relative } from "node:path";
import { fileURLToPath } from "node:url";

const REPO = fileURLToPath(new URL("../../", import.meta.url));
const used: Record<string, Set<string>> = { modules: new Set() };
let at = "modules";
const note = (f: unknown) => {
  const path = f instanceof URL ? fileURLToPath(f) : String(f), rel = relative(REPO, path);
  if (path.startsWith("/") && !rel.startsWith("..")) used[at].add(rel);
};
registerHooks({ load: (url, context, next) => { if (url.startsWith("file:")) note(new URL(url)); return next(url, context); } });
for (const [on, name] of [[fs, "readFileSync"], [fs, "readFile"], [fs, "openSync"], [fs, "createReadStream"], [fs.promises, "readFile"], [fs.promises, "open"]] as [any, string][]) {
  const real = on[name];
  on[name] = function (this: unknown, f: unknown, ...rest: unknown[]) { note(f); return real.call(this, f, ...rest); };
}
syncBuiltinESMExports();

await import("./corpus.ts");
const { runJob, UNITS } = await import("./corpus_units.ts");
const { allRuwat } = await import("../scripts/madd_collisions.ts");
const ruwat = new Set(allRuwat());
/** An item's id without its rāwī, page and numbers. */
const kind = (id: string) => id.replace(/_p\d{3}$/, "").split("|").filter((x) => !ruwat.has(x) && !/^[\d,]+$/.test(x)).join("|");
for (const [id, unit] of Object.entries(UNITS)) {
  at = id;
  used[id] = new Set();
  const kinds = new Map(unit.items().map((x) => [kind(x), x]));
  for (const r of await runJob({ unit: id, items: [...kinds.values()].map((x) => ({ id: x })) })) if (r.fail) throw new Error(`${id}, ${r.id}: ${r.fail.join("; ")}`);
}
console.log(JSON.stringify(Object.fromEntries(Object.entries(used).map(([k, v]) => [k, [...v].sort()]))));
