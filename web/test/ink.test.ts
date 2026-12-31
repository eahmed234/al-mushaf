/**
 * The inks of a drawn page against one another (view_checks.ts `ink`, ink_checks.ts): on every page of every unit that checks
 * page views, two glyphs of different runs touch only where ink_open.json has it. Each unit is held by the test file that
 * reads it (`inkHeld`, registers.ts); a test file that read them all would put them all in one of CI's parts (parts.ts).
 * Here: the faults the check and the comparison must catch. Needs the page views (`./mushaf build`).
 *
 * A touch found that is not registered is a fault, mended or put to the maintainer. When one is mended, take the register down:
 * `node scripts/registers.ts ink` (`--add` only for a check new or widened).
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH } from "../src/justify.ts";
import { layoutPage } from "../src/layout.ts";
import { readerGeometry } from "../src/setting.ts";
import { loadShaper, loadView } from "../scripts/node.ts";
import { UNITS } from "./corpus_units.ts";
import { INK_OPEN, INK_UNITS, inkFaults, inkFound, inkWritten, readRegister, type InkRegister } from "./registers.ts";
import type { ViewCtx } from "./fits.ts";
import { checkView, INK_AS_SET } from "./view_checks.ts";

test("a word moved onto its neighbour is found, under the two words' slots (Ḥafṣ, p. 3)", async () => {
  const shaper = await loadShaper(), v = loadView("hafs", 3);
  const ctx: ViewCtx = { shaper, geom: readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH), fontSha: v.font.sha256 };
  // the first two words of the page's third line, the first at the right
  const line = v.lines.filter((l) => l.type === "text")[2], [one, two] = line.items.flatMap((i) => (i.t === "word" ? [i.slot] : []));
  const between = (x: { a: string; b: string }) => [x.a, x.b].sort().join() === [one, two].sort().join();
  assert.deepEqual(checkView(ctx, v).ink.filter(between), []);
  const moved: ViewCtx["layout"] = (sh, view, o) => {
    const dl = layoutPage(sh, view, o), [p, q] = [one, two].map((s) => dl.words.find((w) => w.slot === s)!);
    return { ...dl, glyphs: dl.glyphs.map((g) => (g.slot === one ? { ...g, x: g.x + q.x1 - p.x0 - 300 * dl.scale } : g)) };
  };
  const touches = checkView({ ...ctx, layout: moved }, v).ink.filter(between);
  assert.ok(touches.some((x) => x.kinds === "text~text" && x.rel === "line"), JSON.stringify(touches));
});

test("the lines are read where the reader sets them: Khalaf's sīn of a sakt, p. 216, meets the line above only at the even pitch", async () => {
  const shaper = await loadShaper(), v = loadView("khalaf_an_hamzah", 216);
  const ctx: ViewCtx = { shaper, geom: readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH), fontSha: v.font.sha256 };
  const sign = () => checkView(ctx, v).ink.filter((x) => x.kinds === "text~over" && x.rel === "lines").map((x) => `${x.a}/${x.b}`);
  assert.deepEqual(sign(), []);
  INK_AS_SET.on = false;
  try { assert.deepEqual(sign(), ["10:65:9/10:66:9"]); } finally { INK_AS_SET.on = true; }
});

/** Two rāwīs drew p. 3 and one p. 4; the first two have a touch on p. 3, the first alone one on p. 4. */
const found = inkFound(Object.fromEntries([["hafs_p003", ["2:6:1"]], ["warsh_p003", ["2:6:1"]], ["hafs_p004", ["2:17:1"]]].map(([id, at]) =>
  [id as string, { views: { ink: (at as string[]).map((a) => ({ a, b: "2:99:1", kinds: "text~text", rel: "line" as const })) } }])));
const KEY = "2:6:1/2:99:1 text~text", ALONE = "2:17:1/2:99:1 text~text";
const AS_FOUND = { [ALONE]: "all" as const, [KEY]: "all" as const };

test("the register: a touch it lacks fails, and one in a rāwī it does not name", () => {
  assert.deepEqual(inkFaults(found, AS_FOUND), []);
  assert.deepEqual(inkFaults(found, { [ALONE]: "all" }), [`new touch "${KEY}" (p003): hafs, warsh`]);
  assert.match(inkFaults(found, { ...AS_FOUND, [KEY]: ["hafs"] }).join(), /also in warsh, which is not registered$/);
  assert.deepEqual(inkWritten(found, {}, false), {});
  assert.deepEqual(inkWritten(found, { [KEY]: ["hafs"] }, false), { [KEY]: ["hafs"] });
  assert.deepEqual(inkWritten(found, {}, true), AS_FOUND);
});

test("the register: a touch no longer found fails, or no longer in a rāwī that draws its page", () => {
  assert.match(inkFaults(found, { ...AS_FOUND, "1:1:1/1:1:2 text~text": "all" }).join(), /^"1:1:1\/1:1:2 text~text": no longer found/);
  assert.match(inkFaults(found, { ...AS_FOUND, [KEY]: ["hafs", "warsh", "qalun"] }).join(), /^$/);   // (qālūn drew no page of it: nothing is asked)
  assert.match(inkFaults(found, { ...AS_FOUND, [ALONE]: ["hafs", "warsh"] }).join(), /^$/);
  const gone = inkFound({ hafs_p003: { views: { ink: [{ a: "2:6:1", b: "2:99:1", kinds: "text~text", rel: "line" }] } }, warsh_p003: { views: { ink: [] } } });
  for (const r of ["all" as const, ["hafs", "warsh"]]) assert.match(inkFaults(gone, { [KEY]: r }).join(), /no longer found in warsh/);
  assert.deepEqual(inkWritten(gone, { [KEY]: "all", [ALONE]: "all" }, false), { [KEY]: ["hafs"] });
});

test("every unit that draws page views is held, in its own test file, and the register names no other", () => {
  assert.deepEqual(INK_UNITS, Object.keys(UNITS).filter((id) => /^(views$|indopak|lines|pauses)/.test(id)));
  for (const id of INK_UNITS) assert.ok(UNITS[id].tests.some((f) => readFileSync(join(import.meta.dirname, f), "utf8").includes("inkHeld(")), `${id}: no test of ${UNITS[id].tests} holds its register`);
  assert.deepEqual(Object.keys(readRegister<InkRegister>(INK_OPEN).units).filter((u) => !INK_UNITS.includes(u)), []);
});
