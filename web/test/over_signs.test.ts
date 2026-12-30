/** The signs over a letter that the text does not write (layout.ts `overSigns`, `placeOver`; the maintainer, 2026-12-24): the
 *  small sīn on the letter a sakt is made on, the empty diamond on the letter of an ishmām or an ikhtilās, the small ḍammah on a
 *  tanwīn read with ḍammah before a sākin. The rule each needs is there once and clear of the line's ink on every page:
 *  view_checks.ts `over`, read by the tests of each corpus unit (corpus.ts `signsOver`). Here: the letter it stands on, the forms
 *  of a stop, the pause signs beside it, and that the words are not moved for it. No word is typed here. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { layoutPage, letterIndex, overFont, overSigns, PAUSE_SIGN, pauseCollisions, SAKT_PAUSE, saktLetter, type DrawList, type FitLine, type PageView, type Run } from "../src/layout.ts";
import { bundleOf, resolve } from "../src/pack.ts";
import { indopakView } from "../src/indopak.ts";
import { withPauseSigns } from "../src/pausesigns.ts";
import { table } from "../src/pause_table.ts";
import { DEFAULT_TEXT_WIDTH, fitMadina, LINE_PITCH, textWidthOf } from "../src/justify.ts";
import { layoutSpaced, readerGeometry } from "../src/setting.ts";
import { stoppedView, type StopBundle } from "../src/stops.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadIndopak, loadShaper, loadView, REPO, viewFiles } from "../scripts/node.ts";
import { PAGES } from "../scripts/madd_collisions.ts";
import { loadPack } from "./packs.ts";
import { SectionsFailed } from "./sections.ts";
import { checkView, onSinLetter } from "./view_checks.ts";

const shaper = await loadShaper(), FONT = overFont(shaper), SIN = FONT.sin!;
const opt = { style: SLICE_STYLE, legend: false, geometry: readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH) };
const words = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).filter((i) => i.t === "word" && i.text != null) as { slot: string; text: string; marks?: { rule: number; cp: [number, number][] }[] }[];
const base = (text: string, j: number) => { const cps = Array.from(text), lt = letterIndex(cps); return cps[lt.indexOf(lt[j])]; };
const HAMZAH = /[\u0621-\u0626\u0654\u0655]/u;

test("the sakt's letter: on al- and shayʾ the sākin right before the hamzah, at a word's end its last read letter", () => {
  const seen = { sakt_al: 0, sakt_mafsul: 0, silent: 0, tanwin: 0 }, V = [...Array(40)].map((_, i) => loadView("khalaf_an_hamzah", i + 3));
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
      } else {
        // the sākin itself: a sukūn or a tanwīn is written on it, whatever follows it (الم, 29:1:1, has neither)
        assert.match(of(lt[j]), /[\u0652\u06e1\u064b-\u064d]/u, `${at}: the letter of the sukūn or the tanwīn`);
        if (lt[j] !== last(w.text)) { assert.equal(lt[j], last(w.text) - 1, at); assert.match(of(lt[j] + 1), /^[\u0627\u0649]/u, `${at}: only a letter not read after it`); seen[/\u064b/u.test(of(lt[j])) ? "tanwin" : "silent"]++; }
      }
      seen[r.cat as "sakt_al"]++;
    }
  }
  assert.ok(seen.sakt_al > 100 && seen.sakt_mafsul > 100 && seen.silent > 2 && seen.tanwin > 20, JSON.stringify(seen));
  // broken input: a word with no sākin before a hamzah has no such letter
  const none = words(V[0]).find((w) => !HAMZAH.test(w.text))!;
  assert.equal(saktLetter(Array.from(none.text), "sakt_al"), -1);
});

test("a sakt inside a word (a reading beside the twenty) is on the sākin before its hamzah", () => {
  const key = (JSON.parse(readFileSync(join(REPO, "build/pack/options/hafs-tayyibah.json"), "utf8")) as { keys: { key: string; pages: number[] }[] }).keys.find((k) => k.key === "sakt_mawsul")!;
  const sakt = { sakt_al: "sakt", sakt_mafsul: "sakt", sakt_mawsul: "sakt" };
  let n = 0;
  for (const p of key.pages.slice(0, 40)) for (const ip of [false, true]) {
    let v = resolve(loadPack("hafs-tayyibah", p), sakt);
    if (ip) v = indopakView(v);
    for (const w of words(v)) for (const r of v.rules.filter((q) => q.slot === w.slot && q.cat === "sakt_mawsul" && q.wajh === "sakt")) {
      const cps = Array.from(w.text), lt = letterIndex(cps), j = saktLetter(cps, r.cat), at = `${w.slot}${ip ? " IndoPak" : ""}`;
      assert.ok(j >= 0, `${at}: no letter found`);
      assert.match(cps.filter((_, i) => lt[i] === lt[j]).join(""), /[\u0652\u06e1]/u, `${at}: a sukūn on it`);
      if (!ip) assert.match(cps.filter((_, i) => lt[i] === lt[j] + 1).join(""), HAMZAH, `${at}: a hamzah after it`);
      n++;
    }
  }
  assert.ok(n > 60, `${n} words`);
});

test("the empty diamond is on the letter its rule marks (al-Kisāʾī, al-Dūrī ʿan Abī ʿAmr, Qālūn), and a word that writes it has no second", () => {
  let n = 0;
  for (const [rawi, pages] of [["abul_harith", [3, 85, 226, 230]], ["duri_abuamr", [8, 9, 87]], ["qalun", [46, 101, 103, 213]]] as [string, number[]][]) for (const p of pages) {
    const v = loadView(rawi, p);
    for (const w of words(v)) {
      const rs = v.rules.filter((r) => r.slot === w.slot);
      for (const o of overSigns(FONT, w.text, w.marks ?? [], rs)) {
        const m = w.marks!.find((x) => x.rule === o.rule)!;
        assert.ok(m.cp.some(([a, b]) => o.at >= a && o.at < b), `${rawi} ${w.slot}`);
        assert.notEqual(base(w.text, o.at), undefined);
        n++;
      }
      // broken input: the same word with no rule has no sign
      assert.deepEqual(overSigns(FONT, w.text, w.marks ?? [], []), []);
    }
  }
  assert.ok(n > 0, "no ishmām or ikhtilās on these pages");
  const v = loadView("warsh", 236), w = words(v).find((x) => x.slot === "12:11:6")!;
  assert.deepEqual(overSigns(FONT, w.text, w.marks ?? [], v.rules.filter((r) => r.slot === w.slot)), []);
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
      const got = overSigns(FONT, w.text, w.marks ?? [], v.rules.filter((r) => r.slot === slot)).length, form = String(f[0]).split("+")[0];
      const joined = overSigns(FONT, plain.get(slot)!.text, plain.get(slot)!.marks ?? [], read.rules.filter((r) => r.slot === slot && r.cat === "sakt_mafsul"));
      if (joined.length) { assert.equal(got, 0, `${slot}: a sakt into the next word at a stop on this one`); count.mafsul = (count.mafsul ?? 0) + 1; }
      // (the word's sakt before its own hamzah, as the page reads it: the naql takes the sign and the rule's line with it)
      const al = (rs: PageView["rules"]) => rs.some((r) => r.slot === slot && r.cat === "sakt_al");
      if (al(read.rules) && (form === "tahqiq" || form === "naql")) {
        assert.equal(got, form === "tahqiq" ? 1 : 0, `${slot} ${form}`);
        assert.equal(al(v.rules), form === "tahqiq", `${slot} ${form}: the line of the sakt`);
        count[form] = (count[form] ?? 0) + 1;
      }
    });
  }
  assert.ok(count.tahqiq > 0 && count.naql > 0 && count.mafsul > 0, JSON.stringify(count));
});

/** The twelve tanwīns before a sākin whose word opens with ḍammah (wafi_farsh/212-224.yaml), by page. */
const TANWINS = [86, 135, 140, 156, 236, 259, 264, 284, 286, 360, 455, 519];
const isDamm = (r: { cat: string; wajh: string }) => r.cat === "iltiqa_sakinayn_tanwin" && r.wajh === "damm";
/** The faults of a page's small ḍammahs: each on the upper stroke of its tanwīn; the strokes of a fatḥ where they were, those of a kasr
 *  lower, the ḍammah in the room they leave (no more than half of it over where their top was); no bar for it. */
function dammFaults(sh: typeof shaper, v: PageView, dl: DrawList, bare: DrawList): { faults: string[]; fath: number; kasr: number } {
  const F = overFont(sh), out = { faults: [] as string[], fath: 0, kasr: 0 }, u = dl.scale;
  const box = (g: DrawList["glyphs"][number]) => { const [a, b, c, d] = sh.inkBounds(g.g); return { l: g.x + a * g.scale, r: g.x + c * g.scale, top: g.y - d * g.scale, foot: g.y - b * g.scale }; };
  for (const w of words(v)) {
    const r = v.rules.find((q) => q.slot === w.slot && isDamm(q)), kasr = /\u064d/u.test(w.text);
    if (!r || !(kasr || /\u064b/u.test(w.text))) continue;
    out[kasr ? "kasr" : "fath"]++;
    const say = (what: string) => out.faults.push(`${v.rawi} ${w.slot}: ${what}`);
    const strokes = (d: DrawList) => d.glyphs.find((g) => g.slot === w.slot && g.g === sh.glyphOf(kasr ? 0x064d : 0x064b))!;
    const sign = dl.glyphs.filter((g) => g.slot === w.slot && g.mark === "over" && g.g === F.damma);
    if (sign.length !== 1) { say(`${sign.length} small ḍammahs`); continue; }
    const s = box(sign[0]), t = box(strokes(dl)), t0 = box(strokes(bare)), down = (t.foot - t0.foot) / u;
    if (!(s.top < t.top && s.foot > t.top - 40 * u && s.foot < t.foot && s.r > t.l && s.l < t.r)) say("not on the upper stroke");
    if (kasr ? down <= 0 || t0.top - s.top > (s.foot - s.top) / 2 : down !== 0) say(`strokes ${down.toFixed(0)} lower`);
    if (sign[0].rule !== r.id || dl.decorations.some((d) => d.kind === "bar" && d.slot === w.slot && d.rule === r.id)) say("a bar beside its sign");
  }
  return out;
}
test("the small ḍammah is on the tanwīn's upper stroke, over the letter or under it, at each of the 134 places in both scripts", async () => {
  const none = (v: PageView) => ({ ...v, rules: v.rules.filter((r) => !isDamm(r)), lines: v.lines.map((l) => (l.type !== "text" ? l : { ...l, items: l.items.map((i) => (i.t === "word" ? { ...i, bars: undefined } : i)) })) }) as PageView;
  // shapers of this test's own, which place each word once (no test here changes how a word is drawn; corpus.test.ts holds it)
  const madinah = await loadShaper(), indopak = await loadIndopak();
  madinah.placed = new Map(); indopak.placed = new Map();
  for (const [ip, sh, want] of [[false, madinah, { fath: 44, kasr: 90 }], [true, indopak, { fath: 44, kasr: 78 }]] as const) {
    const seen = { fath: 0, kasr: 0 };
    let broken = 0, last: [PageView, DrawList, DrawList] | null = null;
    for (const rawi of new Set(viewFiles().map((f) => f.rawi))) for (const page of TANWINS) {
      const v0 = loadView(rawi, page), v = ip ? indopakView(v0) : v0;
      for (const r of v.rules) if (r.cat === "iltiqa_sakinayn_tanwin" && r.wajh === "kasr") assert.deepEqual(overSigns(overFont(sh), words(v).find((w) => w.slot === r.slot)!.text, [], [r]), []);
      if (!v.rules.some(isDamm)) continue;
      const dl = layoutPage(sh, v, opt), f = dammFaults(sh, v, dl, layoutPage(sh, none(v), opt));
      assert.deepEqual(f.faults, []);
      assert.deepEqual(dl.warnings, []);
      seen.fath += f.fath; seen.kasr += f.kasr;
      if (f.kasr) last = [v, dl, layoutPage(sh, none(v), opt)];
    }
    assert.deepEqual(seen, want, ip ? "IndoPak (14:26:5 writes the nūn itself)" : "Madinah");
    // broken inputs: the sign left out; under the strokes; the strokes left where they were
    const [v, dl, bare] = last!, over = dl.glyphs.find((g) => g.mark === "over" && g.g === overFont(sh).damma)!;
    for (const glyphs of [dl.glyphs.filter((g) => g !== over), dl.glyphs.map((g) => (g === over ? { ...g, y: g.y + 400 * dl.scale } : g)), dl.glyphs.map((g) => (g === over ? g : bare.glyphs.find((b) => b.slot === g.slot && b.g === g.g && b.x === g.x) ?? g))])
      if (dammFaults(sh, v, { ...dl, glyphs }, bare).faults.length) broken++;
    assert.equal(broken, 3);
  }
});

test("at a stop on the word the tanwīn is not read, and has no small ḍammah", { skip: !existsSync(stopFile("abul_harith", 264)) && "no stop data for Abū al-Ḥārith p264" }, () => {
  let n = 0;
  for (const [page, slot] of [[264, "15:45:5"], [86, "4:49:14"]] as const) {
    const b = JSON.parse(readFileSync(stopFile("abul_harith", page), "utf8")) as StopBundle, pack = loadPack("abul_harith", page), row = b.pages[String(page)].stops[slot];
    const signs = (v: PageView) => { const w = words(v).find((x) => x.slot === slot)!; return overSigns(FONT, w.text, w.marks ?? [], v.rules.filter((r) => r.slot === slot && r.cat === "iltiqa_sakinayn_tanwin")).length; };
    assert.equal(signs(resolve(pack, {})), 1, `${slot}: joined`);
    row.f.forEach((f, i) => { if (f[2]) { assert.equal(signs(stoppedView(pack, {}, b, row, i)), 0, `${slot} ${f[0]}`); n++; } });
  }
  assert.ok(n >= 2, `${n} stops`);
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

/** The places where the sign over the word's end would be on the sīn or send it past: layout, script, page, word. */
const AT_END = [["madinah15", "madinah", 406, "30:21:14"], ["madinah15", "madinah", 100, "4:140:25"], ["indopak16", "madinah", 248, "16:71:19"],
  ["indopak16", "indopak", 293, "21:30:16"]] as const;
test("at a line's end a pause sign follows its word and is not on a sakt's sīn: the sīn on its letter, nothing past the edge", async () => {
  const indopak = await loadIndopak();
  for (const [layout, script, page, slot] of AT_END) {
    const sh = script === "indopak" ? indopak : shaper, at = `${layout} ${script} p${page} ${slot}`;
    const read = layout === "madinah15" ? loadView("khalaf_an_hamzah", page)
      : (JSON.parse(readFileSync(join(REPO, `build/${layout}/page/${layout}/khalaf_an_hamzah_p${String(page).padStart(3, "0")}.json`), "utf8")) as PageView);
    const v = script === "indopak" ? indopakView(read) : read;
    const geom = { ...readerGeometry(sh.upem, textWidthOf(layout), LINE_PITCH), rows: PAGES[layout].rows };
    const dl = layoutPage(sh, v, { ...opt, geometry: geom }), of = (mark: string) => dl.glyphs.find((g) => g.slot === slot && g.mark === mark)!;
    const box = (g: DrawList["glyphs"][number]) => { const [a, b, c] = sh.inkBounds(g.g); return { l: g.x + a * g.scale * (g.sx ?? 1), r: g.x + c * g.scale * (g.sx ?? 1), foot: g.y - b * g.scale }; };
    const sin = box(of("over")), pause = box(of("pause")), line = dl.lines.find((l) => dl.glyphs.slice(...l.glyphs).includes(of("pause")))!;
    assert.ok(pause.r <= sin.l, `${at}: the sign after the sīn`);
    assert.ok(Math.abs((line.y - pause.foot) / dl.scale - PAUSE_SIGN.foot) < 1, `${at}: at its usual height`);
    assert.ok(line.tail! > 0 && pause.l >= geom.marginLeft - 0.5, `${at}: in room kept for it`);
    // the check itself (every such page is the corpus's, `saktMeetsPause`), and its broken inputs
    if (page !== 406 && page !== 100) continue;
    const ctx = { shaper: sh, geom, fontSha: sh.config.sha256! };
    const fails = () => {
      try { checkView(ctx, v); return []; } catch (e) { assert.ok(e instanceof SectionsFailed); return e.fails.filter((f) => f.startsWith("over:")); }
    };
    // the sign over the word's end (on the sīn, or sending it out), and after the word with no room kept for it
    for (const [flag, want] of page === 100 ? [["after", /the pause sign is over its sīn/]] as const : [["after", /out at the page's edge/], ["room", /past the text's edge/]] as const) {
      SAKT_PAUSE[flag] = false;
      try { assert.match(fails().join("\n"), want, `${at}: ${flag}`); } finally { SAKT_PAUSE[flag] = true; }
    }
    if (page !== 406) continue;
    assert.deepEqual(fails(), [], at);
    // and a sīn off its letter: the letter is under the sīn, not under the pause sign after the word
    let fitted: { run: Run; xs: number } | undefined;
    const spy: FitLine = Object.assign((...a: Parameters<FitLine>) => {
      const f = fitMadina(...a);
      if (a[1].line?.n === line.n) fitted = { run: f.runs[f.runs.length - 1], xs: f.xScale ?? 1 };
      return f;
    }, { pause: fitMadina.pause });
    layoutPage(sh, v, { ...opt, geometry: geom, fitLine: spy });
    const x0 = dl.words.find((w) => w.slot === slot)!.x0, on = (b: { l: number; r: number }) => onSinLetter(sh, v.rules, fitted!.run, x0, dl.scale, fitted!.xs, (b.l + b.r) / 2);
    assert.ok(on(sin) && !on(pause), `${at}: the sīn's letter`);
  }
});

test("the letters are where they are without the signs", () => {
  const v = loadView("khalaf_an_hamzah", 3), dl = layoutPage(shaper, v, opt), bare = layoutPage(shaper, { ...v, rules: v.rules.map((r) => (r.wajh === "sakt" ? { ...r, wajh: "x" } : r)) }, opt);
  const place = (d: DrawList) => d.glyphs.filter((g) => g.mark !== "over").map((g) => [g.g, g.x, g.y]);
  const n = v.rules.filter((r) => /^sakt_(al|mafsul)$/.test(r.cat) && r.wajh === "sakt").length;
  assert.ok(n > 5 && dl.glyphs.filter((g) => g.mark === "over").length === n, `${n} sakts`);
  assert.equal(bare.glyphs.filter((g) => g.mark === "over").length, 0);
  assert.deepEqual(place(dl), place(bare));
});
