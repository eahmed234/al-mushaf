/** The Indo-Pak pause signs on the pages of the three Indo-Pak prints, in the IndoPak script (test/corpus.ts, units
 *  `pauses13_indopak`, `pauses16_indopak`, `pauses15_indopak`; test/pause_checks.ts). What the checks must catch, and the signs
 *  on the Madinah pages: pause_signs.test.ts. */
import assert from "node:assert/strict";
import { table } from "../src/pause_table.ts";
import { signsOver, total, usable } from "./corpus.ts";
import { pageTest } from "./page_test.ts";
import { inkHeld } from "./registers.ts";

for (const id of ["pauses13_indopak", "pauses16_indopak", "pauses15_indopak"])
  pageTest(`every page with the Indo-Pak signs (${id}): the table's signs, each once, on no letter, the lines full`, async (t) => {
    const r = await usable(id);
    assert.deepEqual(r.failures.slice(0, 3), [], `${r.failures.length} of ${r.items} fail`);
    const n = (k: string) => total(r, (c) => c.pauses[k]);
    // Ḥafṣ's pages, all of them there, alone have as many as the table
    assert.ok(n("columns") > Object.keys(table.words).length && n("rows") > Object.keys(table.ends).length);
    t.diagnostic(`${r.items} pages, ${n("columns")} signs after a word (${n("tails")} at a line's end), ${n("rows")} over a circle`);
  });

for (const id of ["pauses13_indopak", "pauses16_indopak", "pauses15_indopak"])
  pageTest(`every page with the Indo-Pak signs (${id}): each sign over a letter once, over its word, clear of the line's ink`, async (t) => t.diagnostic(`${await signsOver(id)} signs`));

for (const id of ["pauses13_indopak", "pauses16_indopak", "pauses15_indopak"])
  pageTest(`every page (${id}): no two inks of different runs touch but where ink_open.json has it`, async (t) => t.diagnostic(`${await inkHeld(id)} places`));
