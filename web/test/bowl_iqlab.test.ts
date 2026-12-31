/**
 * The kasrah and low mīm of an iqlāb on a last jīm or ḥāʾ stand under the whole letter (src/layout.ts `BOWL_IQLAB`), in both
 * scripts: the words of Ḥafṣ's pages that end so (the other rāwīs' in the IndoPak script are the pass over the pages',
 * test/indopak_checks.ts `bowlFault`). With the step off they are in the bowl, the jīm's dot moved for them.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { indopakView } from "../src/indopak.ts";
import { BOWL_IQLAB, pieces, type Item, type PageView, type Piece } from "../src/layout.ts";
import type { Shaper } from "../src/shape.ts";
import { loadIndopak, loadShaper, loadView, VIEWS } from "../scripts/node.ts";
import { BOWL_END, bowlFault } from "./indopak_checks.ts";

type Word = Extract<Item, { t: "word" }>;
const shapers: Record<string, [Shaper, (v: PageView) => PageView]> = {
  madinah: [await loadShaper(), (v) => v], indopak: [await loadIndopak(), (v) => indopakView(v)],
};
const off = <T>(f: () => T): T => {
  BOWL_IQLAB.on = false;
  try { return f(); } finally { BOWL_IQLAB.on = true; }
};

// the pages whose file has such a word (a look at the bytes before any is read as a view)
const PAGES = readdirSync(VIEWS).flatMap((f) => {
  const m = /^hafs_p(\d{3})\.json$/.exec(f);
  return m && /[\u062c-\u062e][\u064b-\u065f]*\u06ed/u.test(readFileSync(join(VIEWS, f), "utf8")) ? [+m[1]] : [];
});
/** Those words as each script writes them, each with its slot. */
const WORDS = Object.entries(shapers).map(([script, [shaper, written]]) => {
  const words = PAGES.flatMap((p) => written(loadView("hafs", p)).lines.flatMap((l) => (l.type === "text" ? l.items : [])))
    .filter((i): i is Word => i.t === "word" && BOWL_END.test(i.text ?? i.hafs ?? "")).map((i) => ({ slot: i.slot, text: (i.text ?? i.hafs)! }));
  return { script, shaper, words };
});

test("the kasrah and the mīm stand under the letter, the word as wide as before and nothing met, in both scripts", () => {
  for (const { script, shaper, words } of WORDS) {
    // (22:5:68, 50:7:10, 54:50:5, 4:114:14)
    assert.ok(words.length >= 4, `${script}: ${words.length} words`);
    for (const { slot, text } of words) {
      const is = pieces(shaper, text), was = off(() => pieces(shaper, text)), at = `${script} ${slot}`;
      assert.equal(bowlFault(shaper, text, is.pieces), null, at);
      assert.match(bowlFault(shaper, text, was.pieces) ?? "", /^the kasrah is not under the letter/, `${at}: the step off, in the bowl`);
      assert.equal(is.advance, was.advance, at);
    }
  }
});

test("the jīm's dot stands where it stands with no mark under it", () => {
  for (const { script, shaper, words } of WORDS) {
    const jims = words.filter((w) => /\u062c[^\u0621-\u064a]*$/u.test(w.text));
    assert.ok(jims.length >= 2, `${script}: ${jims.length} words on a jīm`);
    for (const { slot, text } of jims) {
      const rel = (t: string, ps: readonly Piece[]) => {
        const at = Array.from(t).lastIndexOf("\u062c"), base = ps.find((p) => p.ch === at && !p.over)!, dot = ps.find((p) => p.ch === at && p.over)!;
        return [dot.x - base.x, dot.y - base.y];
      };
      const bare = text.replace(/[\u0650\u064d\u06ed]/gu, ""), want = rel(bare, pieces(shaper, bare).pieces);
      assert.deepEqual(rel(text, pieces(shaper, text).pieces), want, `${script} ${slot}`);
      assert.notDeepEqual(off(() => rel(text, pieces(shaper, text).pieces)), want, `${script} ${slot}: the step off`);
    }
  }
});
