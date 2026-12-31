/**
 * The registers of the drawn page's known faults, as data/audit_open.yaml is the engine's (docs/checks.md): forms_open.json,
 * the touches within a word (unit `forms`, form_checks.ts), and ink_open.json, the touches between a page's runs (section
 * `ink`, ink_checks.ts). What is found and not registered fails, and so does what is registered and no longer found: both
 * only shrink. Here: how each is compared with what a run found. The comparisons are not imported by the checks, so a
 * register or a comparison changed checks no page again.
 *
 * `node scripts/registers.ts [forms] [ink]` writes what a run found into them, taking out and down only; with `--add` it
 * writes all that was found, for a check that is new or widened.
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { usable } from "./corpus.ts";
import type { FormsContribution } from "./form_checks.ts";
import type { InkTouch } from "./ink_checks.ts";

export const FORMS_OPEN = join(import.meta.dirname, "forms_open.json");
export const INK_OPEN = join(import.meta.dirname, "ink_open.json");

export interface FormsRegister { about: string; classes: Record<string, { n: number; example: string }> }
export interface InkRegister { about: string; units: Record<string, Record<string, "all" | string[]>> }
export const readRegister = <T>(f: string): T => JSON.parse(readFileSync(f, "utf8")) as T;

// --- the touches within a word -------------------------------------------------------------------------------------------

/** By class, each text that has it and the first place it is drawn, `rawi p3 2:1:1`. */
export type FormsFound = Map<string, Map<string, string>>;

export function formsFound(contrib: Record<string, FormsContribution>): FormsFound {
  const out: FormsFound = new Map();
  for (const [id, c] of Object.entries(contrib)) for (const [cls, texts] of Object.entries(c.touch)) {
    let m = out.get(cls);
    if (!m) out.set(cls, (m = new Map()));
    for (const [text, at] of Object.entries(texts)) if (!m.has(text)) m.set(text, `${id.split("|")[0]} ${at}`);
  }
  return out;
}

const sorted = <T>(m: Map<string, T>): [string, T][] => [...m].sort(([a], [b]) => (a < b ? -1 : 1));
const some = (texts: Map<string, string>) => [...texts].slice(0, 10).map(([text, at]) => `\n    ${at} ${text}`).join("");

/** What is wrong between what was found and the register: none when they agree. */
export function formsFaults(found: FormsFound, reg: FormsRegister): string[] {
  const out: string[] = [];
  for (const [cls, texts] of sorted(found)) {
    const r = reg.classes[cls], n = texts.size;
    if (!r) out.push(`new class "${cls}": ${n} texts, among them${some(texts)}`);
    else if (n > r.n) out.push(`"${cls}": ${n} texts, ${r.n} registered; among them${some(texts)}`);
    else if (n < r.n) out.push(`"${cls}": ${n} texts, ${r.n} registered: take it down to ${n}`);
  }
  for (const cls of Object.keys(reg.classes)) if (!found.has(cls)) out.push(`"${cls}": no longer found: take it out of the register`);
  return out;
}

/** The classes of a register written from what was found: without `add`, none that was not there and no count raised. */
export function formsWritten(found: FormsFound, old: FormsRegister["classes"], add: boolean): FormsRegister["classes"] {
  return Object.fromEntries(sorted(found).flatMap(([cls, texts]) => {
    if (!add && !old[cls]) return [];
    const [text, at] = texts.entries().next().value!;
    return [[cls, { n: add ? texts.size : Math.min(texts.size, old[cls].n), example: `${at} ${text}` }]];
  }));
}

// --- the touches between a page's runs ------------------------------------------------------------------------------------

/** What a unit's items (`rawi_p003`) found: by touch (`<slot>/<slot> <kind>~<kind>`) the items that have it, and by page
 *  the rāwīs that drew it (a unit may draw a share of them). */
export interface InkFound { touches: Map<string, Set<string>>; drew: Map<string, Set<string>> }

const rawiAt = (item: string): [string, string] => [item.slice(0, -5), item.slice(-3)];

export function inkFound(contrib: Record<string, { views: { ink: InkTouch[] } }>): InkFound {
  const touches: InkFound["touches"] = new Map(), drew: InkFound["drew"] = new Map();
  for (const [id, c] of Object.entries(contrib)) {
    const [rawi, page] = rawiAt(id);
    if (!drew.has(page)) drew.set(page, new Set());
    drew.get(page)!.add(rawi);
    for (const t of c.views.ink) {
      const key = `${t.a}/${t.b} ${t.kinds}`;
      if (!touches.has(key)) touches.set(key, new Set());
      touches.get(key)!.add(id);
    }
  }
  return { touches, drew };
}

/** The rāwīs that have a touch, and those that drew a page it is on. */
function who(items: Set<string>, drew: InkFound["drew"]): { have: Set<string>; drawn: Set<string>; where: string } {
  const at = [...items].map(rawiAt), pages = [...new Set(at.map(([, p]) => p))].sort();
  return { have: new Set(at.map(([r]) => r)), drawn: new Set(pages.flatMap((p) => [...drew.get(p)!])), where: `p${pages.join(", p")}` };
}

export function inkFaults(found: InkFound, reg: Record<string, "all" | string[]>): string[] {
  const out: string[] = [];
  for (const [key, items] of sorted(found.touches)) {
    const { have, drawn, where } = who(items, found.drew), r = reg[key];
    if (!r) { out.push(`new touch "${key}" (${where}): ${[...have].sort().join(", ")}`); continue; }
    if (r !== "all") {
      const more = [...have].filter((x) => !r.includes(x)).sort();
      if (more.length) out.push(`"${key}" (${where}): also in ${more.join(", ")}, which is not registered`);
    }
    // (a rāwī that did not draw the page is not asked for it)
    const gone = (r === "all" ? [...drawn] : r).filter((x) => drawn.has(x) && !have.has(x)).sort();
    if (gone.length) out.push(`"${key}" (${where}): no longer found in ${gone.join(", ")}: the register names those that have it`);
  }
  for (const key of Object.keys(reg)) if (!found.touches.has(key)) out.push(`"${key}": no longer found: take it out of the register`);
  return out;
}

/** A unit's register written from what was found: without `add`, no touch and no rāwī that was not there. */
export function inkWritten(found: InkFound, old: Record<string, "all" | string[]>, add: boolean): Record<string, "all" | string[]> {
  return Object.fromEntries(sorted(found.touches).flatMap(([key, items]) => {
    const { have, drawn } = who(items, found.drew), r = old[key];
    if (!add && !r) return [];
    const kept = [...have].filter((x) => add || r === "all" || r!.includes(x)).sort();
    return kept.length ? [[key, kept.length === drawn.size ? "all" as const : kept]] : [];
  }));
}

/** The units whose pages have the section `ink` (view_checks.ts `checkView`): each is held by the test file that reads it
 *  (`inkHeld`), so that they stay in parts of their own (parts.ts). */
export const INK_UNITS = ["views", "indopak", "lines13", "lines13_indopak", "lines16", "lines16_indopak", "lines15", "lines15_indopak",
  "pauses", "pauses13_indopak", "pauses16_indopak", "pauses15_indopak"];

/** Holds a unit's touches to ink_open.json: the number of places registered for it. */
export async function inkHeld(unit: string): Promise<number> {
  const r = await usable(unit);
  assert.deepEqual(r.failures.slice(0, 3), [], `${unit}: ${r.failures.length} of ${r.items} fail, so its register is not held`);
  assert.ok(r.items > 0 && INK_UNITS.includes(unit), `${unit}: no unit of ink`);
  const found = inkFound(r.contrib), faults = inkFaults(found, readRegister<InkRegister>(INK_OPEN).units[unit] ?? {});
  assert.equal(faults.length, 0, `${unit}: ${faults.length} against ink_open.json:\n${faults.slice(0, 20).join("\n")}`);
  return found.touches.size;
}
