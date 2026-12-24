/** The signs over a letter that the text does not write (layout.ts `overSigns`, `placeOver`; the maintainer, 2026-12-24): the
 *  small sīn on the letter a sakt is made on, the empty diamond on the letter of an ishmām or an ikhtilās. The rule each needs is
 *  there once and clear of the line's ink on every page: view_checks.ts `over`. Here: the letter it stands on, the forms of a stop,
 *  the pause signs beside it, and that the words are not moved for it. No word is typed here. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { layoutPage, letterIndex, overSigns, pauseCollisions, saktLetter, type DrawList, type PageView } from "../src/layout.ts";
import { bundleOf, resolve } from "../src/pack.ts";
import { indopakView } from "../src/indopak.ts";
import { withPauseSigns } from "../src/pausesigns.ts";
import { table } from "../src/pause_table.ts";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH } from "../src/justify.ts";
import { layoutSpaced, readerGeometry } from "../src/setting.ts";
import { stoppedView, type StopBundle } from "../src/stops.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView, REPO } from "../scripts/node.ts";
import { noFailures, total, usable } from "./corpus.ts";
import { loadPack } from "./packs.ts";

const shaper = await loadShaper(), SIN = shaper.glyphOf(0x06dc)!;
const opt = { style: SLICE_STYLE, legend: false, geometry: readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH) };
const words = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).filter((i) => i.t === "word" && i.text != null) as { slot: string; text: string; marks?: { rule: number; cp: [number, number][] }[] }[];
const base = (text: string, j: number) => { const cps = Array.from(text), lt = letterIndex(cps); return cps[lt.indexOf(lt[j])]; };
const HAMZAH = /[\u0621-\u0626\u0654\u0655]/u;

test("every page of every rāwī, in either script and layout: each sign once, over its word, clear of the line's ink", async (t) => {
  for (const id of ["views", "indopak", "lines13", "lines13_indopak", "pauses", "pauses13_indopak"]) {
    const r = await usable(id);
    noFailures(r, "over");
    const n = total(r, (c) => c.views.over);
    assert.ok(n > 1000, `${id}: ${n} signs`);
    t.diagnostic(`${id}: ${n} signs`);
  }
});

test("the sakt's letter: on al- and shayʾ the sākin right before the hamzah, at a word's end its last read letter", () => {
  const seen = { sakt_al: 0, sakt_mafsul: 0, silent: 0 }, V = [...Array(40)].map((_, i) => loadView("khalaf_an_hamzah", i + 3));
  const last = (text: string) => { const cps = Array.from(text), lt = letterIndex(cps); return Math.max(...lt); };
  for (const ip of [false, true]) for (const v0 of V) {
    const v = ip ? indopakView(v0) : v0;
    for (const w of words(v)) for (const r of v.rules.filter((q) => q.slot === w.slot && q.wajh === "sakt")) {
      if (r.cat !== "sakt_al" && r.cat !== "sakt_mafsul") continue;
      const cps = Array.from(w.text), lt = letterIndex(cps), j = saktLetter(cps, r.cat), at = `${w.slot}${ip ? " IndoPak" : ""}`;
      assert.ok(j >= 0, `${at}: no letter found`);
      const of = (k: number) => cps.filter((_, i) => lt[i] === k).join("");
      if (r.cat === "sakt_al") {
        assert.match(of(lt[j]), /[\u0652\u06e1]/u, `${at}: a sukūn on it`);
        assert.ok(/^[\u0644\u064a\u06cc\u0649]/u.test(of(lt[j])), `${at}: the lām or the yāʾ`);
        if (!ip) assert.match(of(lt[j] + 1), HAMZAH, `${at}: a hamzah after it`);
      } else if (lt[j] === last(w.text)) assert.ok(!/\u06df/u.test(of(lt[j])), `${at}: a letter that is not read`);
      else { assert.equal(lt[j], last(w.text) - 1, at); assert.match(of(lt[j] + 1), /^\u0627/u, `${at}: only an alif not read after it`); seen.silent++; }
      seen[r.cat as "sakt_al"]++;
    }
  }
  assert.ok(seen.sakt_al > 100 && seen.sakt_mafsul > 100, JSON.stringify(seen));
  // broken input: a word with no sākin before a hamzah has no such letter
  const none = words(V[0]).find((w) => !HAMZAH.test(w.text))!;
  assert.equal(saktLetter(Array.from(none.text), "sakt_al"), -1);
});

test("the empty diamond is on the letter its rule marks (al-Kisāʾī, al-Dūrī ʿan Abī ʿAmr, Qālūn), and a word that writes it has no second", () => {
  let n = 0;
  for (const [rawi, pages] of [["abul_harith", [3, 85, 226, 230]], ["duri_abuamr", [8, 9, 87]], ["qalun", [46, 101, 103, 213]]] as [string, number[]][]) for (const p of pages) {
    const v = loadView(rawi, p);
    for (const w of words(v)) {
      const rs = v.rules.filter((r) => r.slot === w.slot);
      for (const o of overSigns(SIN, w.text, w.marks ?? [], rs)) {
        const m = w.marks!.find((x) => x.rule === o.rule)!;
        assert.ok(m.cp.some(([a, b]) => o.at >= a && o.at < b), `${rawi} ${w.slot}`);
        assert.notEqual(base(w.text, o.at), undefined);
        n++;
      }
      // broken input: the same word with no rule has no sign
      assert.deepEqual(overSigns(SIN, w.text, w.marks ?? [], []), []);
    }
  }
  assert.ok(n > 0, "no ishmām or ikhtilās on these pages");
  const v = loadView("warsh", 236), w = words(v).find((x) => x.slot === "12:11:6")!;
  assert.deepEqual(overSigns(SIN, w.text, w.marks ?? [], v.rules.filter((r) => r.slot === w.slot)), []);
});

const stopFile = (rawi: string, page: number) => join(REPO, "build/stop/madinah15", rawi, `${bundleOf(page)}.json`);
test("at a stop the sīn stays where the hamzah does and goes with it: none in the naql, none into a word not read on to", { skip: !existsSync(stopFile("khalaf_an_hamzah", 3)) && "no stop data for Khalaf p3" }, () => {
  const count: Record<string, number> = {};
  for (const page of [3, 4]) {
    const b = JSON.parse(readFileSync(stopFile("khalaf_an_hamzah", page), "utf8")) as StopBundle, pack = loadPack("khalaf_an_hamzah", page);
    const read = resolve(pack, {}), plain = new Map(words(read).map((w) => [w.slot, w]));
    for (const [slot, row] of Object.entries(b.pages[String(page)].stops)) row.f.forEach((f, i) => {
      if (!f[2]) return;
      const v = stoppedView(pack, {}, b, row, i), w = words(v).find((x) => x.slot === slot)!;
      const got = overSigns(SIN, w.text, w.marks ?? [], v.rules.filter((r) => r.slot === slot)).length, form = String(f[0]).split("+")[0];
      const joined = overSigns(SIN, plain.get(slot)!.text, plain.get(slot)!.marks ?? [], read.rules.filter((r) => r.slot === slot && r.cat === "sakt_mafsul"));
      if (joined.length) { assert.equal(got, 0, `${slot}: a sakt into the next word at a stop on this one`); count.mafsul = (count.mafsul ?? 0) + 1; }
      if (v.rules.some((r) => r.slot === slot && r.cat === "sakt_al") && (form === "tahqiq" || form === "naql")) {
        assert.equal(got, form === "tahqiq" ? 1 : 0, `${slot} ${form}`);
        count[form] = (count[form] ?? 0) + 1;
      }
    });
  }
  assert.ok(count.tahqiq > 0 && count.naql > 0 && count.mafsul > 0, JSON.stringify(count));
});

test("beside an Indo-Pak pause sign the sīn keeps clear of its whole box (Khalaf, the five pages where it did not)", () => {
  const hits = (dl: DrawList) => dl.lines.flatMap((l) => pauseCollisions(shaper, { glyphs: dl.glyphs.slice(...l.glyphs), scale: dl.scale }).filter((h) => h.dist < 20));
  let caught = 0;
  for (const p of [354, 369, 474, 524, 549]) {
    const dl = layoutSpaced(shaper, withPauseSigns(loadView("khalaf_an_hamzah", p), table), opt);
    assert.deepEqual(hits(dl), [], `p${p}`);
    // broken input: every sīn a third of its height nearer its pause sign's side
    const near = { ...dl, glyphs: dl.glyphs.map((g) => (g.mark === "over" ? { ...g, x: g.x + (dl.glyphs.find((q) => q.mark === "pause" && q.slot === g.slot)?.x ?? g.x) - g.x } : g)) };
    if (hits(near).length) caught++;
  }
  assert.ok(caught >= 3, `${caught} of 5 pages`);
});

test("the letters are where they are without the signs", () => {
  const v = loadView("khalaf_an_hamzah", 3), dl = layoutPage(shaper, v, opt), bare = layoutPage(shaper, { ...v, rules: v.rules.map((r) => (r.wajh === "sakt" ? { ...r, wajh: "x" } : r)) }, opt);
  const place = (d: DrawList) => d.glyphs.filter((g) => g.mark !== "over").map((g) => [g.g, g.x, g.y]);
  const n = v.rules.filter((r) => /^sakt_(al|mafsul)$/.test(r.cat) && r.wajh === "sakt").length;
  assert.ok(n > 5 && dl.glyphs.filter((g) => g.mark === "over").length === n, `${n} sakts`);
  assert.equal(bare.glyphs.filter((g) => g.mark === "over").length, 0);
  assert.deepEqual(place(dl), place(bare));
});
