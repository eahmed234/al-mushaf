/** The card's "where" line (src/card.ts): the rāwī's āyah and the word's place in it, over real page views. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { placeLine, wordPlace } from "../src/card.ts";
import { verseOf, type PageView } from "../src/layout.ts";
import { loadView } from "../scripts/node.ts";

const words = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items : []));

test("under Ḥafṣ's count the word is the slot's own, on the whole page", () => {
  const v = loadView("hafs", 3);
  let n = 0;
  for (const it of words(v)) if (it.t === "word") {
    const [s, a, k] = it.slot.split(":").map(Number);
    assert.deepEqual(wordPlace(v, it.slot), { surah: s, ayah: a, word: k, hafs: `${s}:${a}` }, it.slot);
    n++;
  }
  assert.ok(n > 40);
});

test("another count: the rāwī's āyah, and the word counted from that āyah's own start", () => {
  const v = loadView("warsh", 3);
  const items = words(v);
  const end = items.findIndex((x) => x.t === "ayah");
  const after = items.slice(end + 1).filter((x) => x.t === "word");
  for (const [i, it] of after.slice(0, 3).entries()) {
    const p = wordPlace(v, it.slot);
    assert.equal(p.word, i + 1, it.slot);
    assert.equal(p.ayah, verseOf(v, it.slot));
    assert.notEqual(`${p.surah}:${p.ayah}`, p.hafs, "page 3 of Warsh is one behind Ḥafṣ");
  }
  // before the first āyah end the page does not show where the āyah began: no number unless the index says it began here
  const first = items[1];
  assert.equal(wordPlace(v, first.slot).word, null);
  assert.equal(wordPlace(v, first.slot, false).word, null);
  assert.equal(wordPlace(v, first.slot, true).word, 2);
});

test("the line names the count only where its āyah is not Ḥafṣ's", () => {
  assert.equal(placeLine({ surah: 2, ayah: 14, word: 9, hafs: "2:14" }, "al-Kūfī"), "Āyah 2:14 · word 9");
  assert.equal(placeLine({ surah: 2, ayah: 13, word: 9, hafs: "2:14" }, "al-Madanī al-akhīr"), "Āyah 2:13 · word 9 · al-Madanī al-akhīr · Ḥafṣ 2:14");
  assert.equal(placeLine({ surah: 2, ayah: 13, word: null, hafs: "2:14" }, undefined), "Āyah 2:13 · Ḥafṣ 2:14");
  assert.equal(placeLine({ surah: 2, ayah: null, word: null, hafs: "2:14" }, "x"), "Ḥafṣ 2:14");
});
