/**
 * Writes the registers of the drawn page's known faults (test/registers.ts) from a run of the units that find them:
 * `node scripts/registers.ts forms`, `… ink`, or both. What is no longer found is taken out and counts come down; nothing is
 * put in without `--add`, which is for a check that is new or widened. A unit with a failing item writes nothing.
 */
import { writeFileSync } from "node:fs";
import { runUnits } from "../test/corpus.ts";
import { FORMS_OPEN, formsFound, formsWritten, INK_OPEN, INK_UNITS, inkFound, inkWritten, readRegister, type FormsRegister, type InkRegister } from "../test/registers.ts";

const args = process.argv.slice(2), add = args.includes("--add");
const what = args.filter((a) => a !== "--add");
if (!what.length || what.some((a) => a !== "forms" && a !== "ink")) throw new Error("registers: forms, ink, or both, and --add");

const units = [...(what.includes("forms") ? ["forms"] : []), ...(what.includes("ink") ? INK_UNITS : [])];
const results = await runUnits(units, { log: console.log });
for (const [id, r] of Object.entries(results)) if (r.error || r.failures.length || !r.items) throw new Error(`registers: nothing written, ${id}: ${r.error ?? (r.failures[0] ? `${r.failures[0].id}: ${r.failures[0].fails[0]}` : "no items")}`);

/** A register as it is kept: an entry a line. */
const entries = (o: Record<string, unknown>, indent: string) => Object.entries(o).map(([k, v]) => `${indent}${JSON.stringify(k)}: ${JSON.stringify(v)}`).join(",\n");
if (what.includes("forms")) {
  const old = readRegister<FormsRegister>(FORMS_OPEN);
  const classes = formsWritten(formsFound(results.forms.contrib), old.classes, add);
  writeFileSync(FORMS_OPEN, `{\n "about": ${JSON.stringify(old.about)},\n "classes": {\n${entries(classes, "  ")}\n }\n}\n`);
  console.log(`forms_open.json: ${Object.keys(classes).length} classes`);
}
if (what.includes("ink")) {
  const old = readRegister<InkRegister>(INK_OPEN);
  const kept = INK_UNITS.map((id) => [id, inkWritten(inkFound(results[id].contrib), old.units[id] ?? {}, add)] as const).filter(([, u]) => Object.keys(u).length);
  writeFileSync(INK_OPEN, `{\n "about": ${JSON.stringify(old.about)},\n "units": {\n${kept.map(([id, u]) => `  ${JSON.stringify(id)}: {\n${entries(u, "   ")}\n  }`).join(",\n")}\n }\n}\n`);
  for (const [id, u] of kept) console.log(`ink_open.json ${id}: ${Object.keys(u).length} places`);
}
