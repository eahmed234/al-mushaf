/** The ṭūl sign against other ink over every page of Warsh as the reader draws it (scripts/madd_collisions.ts): none touches
 *  another glyph, the line above included, and the closest keeps its clearance. Needs build/pack and build/madd_data
 *  (`python -m render.madd_data build`); about 20 s on seven threads (WEB_JOBS sets them; 0: this thread, about 75 s). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { availableParallelism } from "node:os";
import { BOAT_LIFT } from "../src/madd_shapes.ts";
import { measure, measureAll, type Fault } from "../scripts/madd_collisions.ts";
import { BUILT_WHY, builtMadd } from "./madd_built.ts";

const skip = !builtMadd() && BUILT_WHY;
const jobs = process.env.WEB_JOBS !== undefined && process.env.WEB_JOBS !== "" ? Math.max(0, Math.floor(+process.env.WEB_JOBS)) : Math.min(7, availableParallelism());
const all = Array.from({ length: 604 }, (_, i) => i + 1);

test("all 604 Warsh pages: no ṭūl sign touches other ink, and each keeps its clearance", { skip, timeout: 600_000 }, async () => {
  const c = await measureAll("warsh", all, jobs);
  assert.equal(c.pages, 604);
  assert.ok(c.signs > 5000, `${c.signs} signs: the check measured too few`);
  assert.equal(c.touching, 0, JSON.stringify(c.worst.slice(0, 5)));
  assert.ok(c.min >= 20, `closest ${c.min}: ${JSON.stringify(c.worst.slice(0, 3))}`);
  // (last measured: 581 within 40 units of other ink, none under 22)
  assert.ok(c.within < 0.2 * c.signs, `${c.within} of ${c.signs} within 40 units`);
});

/** The faults the check must catch, each on pages where the sign stands near other ink (p3: a small alif under the sign;
 *  p497: a hamzah on a wāw with its tanwīn; p15, p77: others). */
const SAMPLE = [3, 15, 77, 497];
const signs = (g: { maddB?: boolean; path?: string }) => g.maddB === true && g.path !== undefined;
const FAULTS: Record<string, Fault> = {
  "the sign forced onto the line above": (dl) => ({ ...dl, glyphs: dl.glyphs.map((g) => (signs(g) ? { ...g, y: g.y - 0.6 * (dl.height / 15) } : g)) }),
  "BOAT_LIFT 0, the sign back on the small alif": (dl) => ({ ...dl, glyphs: dl.glyphs.map((g) => (signs(g) ? { ...g, y: g.y + BOAT_LIFT * g.scale } : g)) }),
  "the lift kept before a hamzah on a wāw": (dl) => ({ ...dl, glyphs: dl.glyphs.map((g) => (signs(g) ? { ...g, y: g.y - BOAT_LIFT * g.scale } : g)) }),
};

test("the check catches the faults: a sign on the line above, no lift over a small alif, the lift over a wāw's hamzah", { skip, timeout: 600_000 }, async () => {
  const ok = await measure("warsh", SAMPLE);
  assert.equal(ok.touching, 0);
  assert.ok(ok.min >= 20, `closest ${ok.min}`);
  const up = await measure("warsh", SAMPLE, FAULTS["the sign forced onto the line above"]);
  assert.ok(up.touching >= 1, `forced up: ${up.touching} touching`);
  const flat = await measure("warsh", SAMPLE, FAULTS["BOAT_LIFT 0, the sign back on the small alif"]);
  assert.ok(flat.min < 12, `no lift: closest ${flat.min}`);
  const wide = await measure("warsh", [497], FAULTS["the lift kept before a hamzah on a wāw"]);
  assert.ok(wide.min < 5, `lift on p497: closest ${wide.min}`);
});
