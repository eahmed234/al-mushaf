/** The 13-line, 16-line and Indo-Pak 15-line pages, in the Madinah script and in the IndoPak: the checks of every page view on
 *  each (test/corpus.ts, units `lines13`, `lines16`, `lines15` and each `_indopak`; corpus_units.ts `pairUnit`). */
import assert from "node:assert/strict";
import { signsOver, total, usable } from "./corpus.ts";
import { pageTest } from "./page_test.ts";
import { inkHeld } from "./registers.ts";

for (const [id, n, script] of [["lines13", 13, "Madinah"], ["lines13_indopak", 13, "IndoPak"], ["lines16", 16, "Madinah"], ["lines16_indopak", 16, "IndoPak"], ["lines15", "Indo-Pak 15", "Madinah"], ["lines15_indopak", "Indo-Pak 15", "IndoPak"]] as const)
  pageTest(`the ${n}-line pages in the ${script} script: the same checks`, async (t) => {
    const r = await usable(id);
    assert.deepEqual(r.failures.slice(0, 3), [], `${r.failures.length} of ${r.items} fail`);
    t.diagnostic(`${r.items} pages, ${total(r, (c) => c.views.shifted)} with a line moved`);
  });

for (const id of ["lines13", "lines13_indopak", "lines16", "lines16_indopak", "lines15", "lines15_indopak"])
  pageTest(`every page (${id}): each sign over a letter once, over its word, clear of the line's ink`, async (t) => t.diagnostic(`${await signsOver(id)} signs`));

for (const id of ["lines13", "lines13_indopak", "lines16", "lines16_indopak", "lines15", "lines15_indopak"])
  pageTest(`every page (${id}): no two inks of different runs touch but where ink_open.json has it`, async (t) => t.diagnostic(`${await inkHeld(id)} places`));
