/** The madd signs (src/madd.ts): the view's madd places rewritten by their length (qaṣr no maddah,
 *  tawassuṭ the maddah, ṭūl the second form), from the madd data (engine/src/madd_data.rs) as built. Needs build/pack and build/madd_data. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { layoutPage, tulShape, type DrawGlyph, type DrawList, type PageView } from "../src/layout.ts";
import { clearance } from "./madd_check.ts";
import { touches } from "./form_checks.ts";
import { clearOf, drawnPolys, outlineDist, outlinePoints, type Pt } from "../src/outline.ts";
import { madinaGeometry } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { slimCatalogue } from "../src/publish.ts";
import { pageChoice, resolve } from "../src/pack.ts";
import { wholeChoice } from "../src/options.ts";
import { asSpelt, BY_KIND, formOf, MADD_CATS, MADDAH, maddView, PARTED, type MaddPlaced, type MaddSide } from "../src/madd.ts";
import { MAST } from "../src/madd_shapes.ts";
import { loadIndopak, loadShaper, REPO } from "../scripts/node.ts";
import { loadPack, loadStops } from "./packs.ts";
import { stoppedView } from "../src/stops.ts";
import { LAM_HAMZAH_ALIF, SIGN_GLYPH, SIGN_SHAPE } from "../src/shape.ts";
import { pieces, placeSquare, SMALL_CENTRED, SOUND_SIGN } from "../src/layout.ts";
import { builtMadd, maddSide, readerPage } from "./madd_built.ts";

const ok = builtMadd();
/** Where the signs of a Warsh page sit: the page's rows for every wajh its words take. */
const side = (page = 3): MaddSide => maddSide("warsh", page);
const view = (badal: string, ya: string, page = 3): PageView => {
  const cat = slimCatalogue(JSON.parse(readFileSync(join(REPO, "build/pack/options/warsh.json"), "utf8")));
  const pack = loadPack("warsh", page);
  return resolve(pack, pageChoice(pack, wholeChoice(cat, { badal, imala_ya: ya, madd_arid: "ishba" })).choice);
};
const words = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).filter((i) => i.t === "word");

test("an outline is its own font's: one glyph number in two fonts, asked one after the other", async () => {
  const g = { g: 53, x: 0, y: 0, scale: 1, colour: "", slot: null }, a = await loadShaper(), b = await loadIndopak();
  const width = (s: typeof a) => Math.max(...drawnPolys(s, g).flat().map((p) => p[0]));
  for (const s of [a, b, a]) assert.ok(Math.abs(width(s) - s.inkBounds(53)[2]) < 2, `${width(s)}, the font's ${s.inkBounds(53)[2]}`);
  assert.notDeepEqual(drawnPolys(a, g), drawnPolys(b, g));   // (one cache for both gave the first font's for the second)
});

test("the distance of two outlines, and the first move that is clear", () => {
  const box = (x: number, y: number, w: number, h: number): Pt[] => [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
  const a = [box(0, 0, 100, 100)], b = [box(130, 0, 50, 100)];
  assert.equal(outlineDist(a, b), 30);
  assert.equal(outlineDist(a, b, 20), Infinity);   // (not under `below`)
  assert.equal(outlineDist(a, [box(20, 20, 10, 10)]), 0);   // (one inside the other: they overlap)
  assert.equal(outlineDist([box(20, 20, 10, 10)], a), 0);
  assert.equal(outlineDist(a, [box(103, 104, 10, 10)]), 5);
  const P = outlinePoints(a, 10), moves: Pt[] = [[0, 0], [5, 0], [-15, 0], [0, -200]];
  assert.deepEqual(clearOf(P, b, 30, moves), [0, 0]);
  assert.deepEqual(clearOf(P, b, 40, moves), [-15, 0]);   // (the way toward it is passed over)
  assert.deepEqual(clearOf(P, [...b, box(-60, 0, 30, 100)], 40, moves), [0, -200]);
  assert.equal(clearOf(P, b, 40, moves.slice(0, 2)), null);
});

test("lengths only from the decision's numbers", () => {
  const al = { qasr: 1, tawassut: 2, tul: 3 };
  assert.equal(formOf(al, "badal", "qasr"), "none");
  assert.equal(formOf(al, "badal", "tawassut"), "A");
  assert.equal(formOf(al, "badal", "tul"), "B");
  assert.equal(formOf(al, "munfasil", "ishba"), null);
  assert.equal(formOf(al, "madd_arid", "tawassut"), null);
  // (a wajh of two parts has the length of the one that is a length; one that says none has no sign)
  assert.equal(formOf(al, "kabir_madd_damm", "tawassut+idgham_ishmam"), "A");
  assert.equal(formOf(al, "kabir_madd_kasr", "rawm+qasr"), "none");
  assert.equal(formOf(al, "kabir_madd_kasr", "rawm"), null);
});

/** Badal places whose letter does not carry a maddah as its length says (the check), and ranges that left their word. */
function faults(v: PageView, placed: MaddPlaced[], want: string): string[] {
  const ws = new Map(words(v).map((w) => [w.slot, w as { text: string; marks?: { cp: [number, number][] }[] }]));
  const out: string[] = [];
  for (const p of placed) {
    if (p.cat !== "badal" || !p.cp) continue;
    const letter = Array.from(ws.get(p.slot)!.text).slice(...p.cp).join("");
    if ((letter.includes(MADDAH) || letter[0] === "\u0622") !== (want !== "none")) out.push(p.slot);
  }
  for (const w of ws.values()) {
    if (w.text == null) continue;
    const n = Array.from(w.text).length;
    for (const m of w.marks ?? []) for (const [a, z] of m.cp) if (!(a >= 0 && z <= n && a < z)) out.push(`range ${a}-${z}`);
  }
  return out;
}

test("Warsh p3: each badal letter gets the maddah its length says, and every range stays on its letters", { skip: !ok && "no madd data" }, async () => {
  for (const [b, ya, want] of [["qasr", "fath", "none"], ["tawassut", "taqlil", "A"], ["tul", "taqlil", "B"]] as const) {
    const before = view(b, ya);
    const { view: v, placed } = maddView(before, side());
    assert.ok(placed.filter((p) => p.cat === "badal" && p.form === want).length >= 7, b);
    assert.deepEqual(faults(v, placed, want), [], b);
    // the words' letters unchanged but for maddahs
    const old = new Map(words(before).map((w) => [w.slot, w as { text: string | null }]));
    for (const w of words(v) as { slot: string; text: string | null }[]) {
      if (w.text == null) continue;
      assert.equal(w.text.replaceAll(MADDAH, ""), old.get(w.slot)!.text!.replaceAll(MADDAH, ""), w.slot);
    }
    const bWords = new Set(placed.filter((p) => p.form === "B").map((p) => p.slot)).size;
    assert.equal(words(v).filter((w) => (w as { maddB?: unknown[] }).maddB).length, bWords);
  }
});

test("the ṣilah of the plural mīm and the ibdāl before a sākin are ṭūl, and so is every lāzim", { skip: !ok && "no madd data" }, async () => {
  const at = async (page: number, slot: string, choice: Record<string, string> = {}, side?: (s: MaddSide) => MaddSide) => {
    const r = readerPage("warsh", page, choice);
    const w = words(side ? maddView(r.view, side(maddSide("warsh", page))).view : r.madd.view).find((x) => (x as { slot: string }).slot === slot) as { text: string; maddB?: [number, number][] };
    return (w.maddB ?? []).map(([a, b]) => Array.from(w.text).slice(a, b).join("")).sort();
  };
  const SILAH = "\u06e5" + MADDAH, ALIF = "\u0627" + MADDAH;
  assert.deepEqual(await at(3, "2:6:5"), [SILAH]);
  assert.deepEqual(await at(3, "2:6:6"), [SILAH]);
  assert.deepEqual(await at(3, "2:6:6", { hamzatayn: "ibdal" }), [ALIF, SILAH].sort());
  assert.deepEqual(await at(1, "1:7:9"), [ALIF]);
  assert.equal((await at(50, "3:1:1")).length, 2);   // the lām as the mīm beside it
  assert.deepEqual(await at(214, "10:51:7"), [ALIF]);   // āl-āna: the badal's qaṣr takes nothing off it
  // broken input: the rows without those no rule names draw none of them
  const old = (s: MaddSide): MaddSide => ({ ...s, places: Object.fromEntries(Object.entries(s.places).map(([k, t]) => [k, Object.fromEntries(Object.entries(t).map(([x, rs]) => [x, rs.filter((r) => r.i !== null)]))])) });
  assert.deepEqual(await at(3, "2:6:6", { hamzatayn: "ibdal" }, old), []);
});

test("a word stopped on: its muttaṣil keeps the sign, its munfaṣil to the next word has none", { skip: !(ok && loadStops("warsh", 3) && loadStops("khallad", 3)) && "no madd or stop data" }, () => {
  /** The stopped word's maddahs and ṭūl signs, on the stop's default form or the one named. */
  const at = (page: number, slot: string, stopped = true, rawi = "warsh", form?: string, of = (s: MaddSide) => s) => {
    const pack = loadPack(rawi, page), b = loadStops(rawi, page)!, row = b.pages[String(page)].stops[slot];
    const f = form === undefined ? row?.d ?? 0 : row.f.findIndex((x) => x[0] === form);
    const v = maddView(row ? stoppedView(pack, {}, b, row, f) : resolve(pack, {}), of(maddSide(rawi, page)), new Set(stopped ? [slot] : [])).view;
    const w = words(v).find((x) => (x as { slot: string }).slot === slot) as { text: string; maddB?: unknown[] };
    return [w.text.split(MADDAH).length - 1, w.maddB?.length ?? 0];
  };
  assert.deepEqual(at(3, "2:13:12"), [1, 1]);   // ٱلسُّفَهَآءُ: a rule fewer before it at the stop, so numbered anew
  assert.deepEqual(at(2, "2:4:3"), [0, 0]);     // بِمَآ: the next word's hamzah is not reached
  assert.deepEqual(at(197, "9:64:12"), [0, 0]); // ٱسۡتَهۡزِءُوٓاْ: a badal at the stop, qaṣr, on the letter the rows name for the munfaṣil
  // the hamzah in the word is met at a stop too (wafi 73; budur 24), with one at its end beside it or not
  assert.deepEqual(at(4, "2:21:1"), [1, 1]);      // يَٰٓأَيُّهَا
  assert.deepEqual(at(237, "12:17:2"), [1, 1]);   // يَٰٓأَبَانَآ
  const khallad = (page: number, slot: string, form: string, of?: (s: MaddSide) => MaddSide) => at(page, slot, true, "khallad", form, of);
  assert.deepEqual(khallad(4, "2:21:1", "tahqiq"), [1, 1]);
  // written otherwise: the length is the form's name's (wafi 114)
  assert.deepEqual(khallad(4, "2:21:1", "tashil_madd"), [1, 1]);
  assert.deepEqual(khallad(4, "2:21:1", "tashil_qasr"), [0, 0]);
  assert.deepEqual(khallad(2, "2:5:1", "tashil_madd"), [1, 1]);
  // one text of two lengths: as it is written
  assert.deepEqual([khallad(3, "2:6:4", "ibdal_madd"), khallad(3, "2:6:4", "ibdal_tawassut"), khallad(3, "2:6:4", "ibdal_qasr")], [[1, 0], [1, 0], [0, 0]]);
  // broken input: the page's words alone, without the rows of the stops' texts
  const joined = (s: MaddSide): MaddSide => ({ ...s, places: { ...s.places, "2:5:1": Object.fromEntries(Object.entries(s.places["2:5:1"]).filter(([, rs]) => rs.some((r) => r.i !== null))) } });
  assert.deepEqual(khallad(2, "2:5:1", "tashil_madd", joined), [1, 0]);
  // broken inputs: rows found by their number alone; the parted munfaṣil left as the text has it; the word not said to be stopped on
  BY_KIND.on = false;
  try { assert.deepEqual(at(3, "2:13:12"), [1, 0]); } finally { BY_KIND.on = true; }
  PARTED.on = false;
  try { assert.deepEqual(at(2, "2:4:3"), [1, 0]); } finally { PARTED.on = true; }
  assert.deepEqual(at(2, "2:4:3", false), [1, 0]);
});

test("broken inputs: the check catches a sign one letter off and a qaṣr read as tawassuṭ", { skip: !ok && "no madd data" }, async () => {
  const { view: v, placed } = maddView(view("tawassut", "taqlil"), side());
  const off = placed.map((p) => (p.cp ? { ...p, cp: [p.cp[1], p.cp[1] + 1] as [number, number] } : p));
  assert.ok(faults(v, off, "A").length >= 5);
  const q = maddView(view("qasr", "fath"), side());
  assert.ok(faults(q.view, q.placed, "A").length >= 5);
});

test("the signs: off by default, bars of the madd kinds dropped, a ṭūl drawn as its own shape", { skip: !ok && "no madd data" }, async () => {
  const shaper = await loadShaper();
  const geometry = madinaGeometry(1040, shaper.upem);
  const { view: v, placed } = maddView(view("tul", "taqlil"), side());
  const nB = placed.filter((p) => p.form === "B").length;  // badal ṭūl 9, munfaṣil 10, muttaṣil 4 (ishbāʿ is ṭūl), the plural mīm's ṣilah 4
  assert.equal(nB, 27);
  const plain = layoutPage(shaper, v, { style: SLICE_STYLE, geometry });
  const signed = layoutPage(shaper, v, { style: SLICE_STYLE, geometry, maddSign: true, noBars: MADD_CATS });
  assert.equal(signed.glyphs.filter((g) => g.path && g.maddB).length, nB);
  assert.equal(signed.glyphs.length, plain.glyphs.length);
  assert.ok(plain.glyphs.every((g) => !g.path && !g.maddB));
  assert.ok(signed.decorations.every((d) => d.kind !== "bar" || !MADD_CATS.has(d.label.split(":")[0])));
});

test("the ṭūl sign: a shape of its own near the maddah's size; the clearance check catches a sign on the line above", { skip: !ok && "no madd data" }, async () => {
  const shaper = await loadShaper();
  const geometry = madinaGeometry(1040, shaper.upem);
  const m = shaper.glyphOf(0x0653)!;
  const [, , w, h] = shaper.inkBounds(m);
  const s = tulShape(shaper, m);
  const [x0, y0, x1, y1] = s.box;
  assert.ok(x1 - x0 > 0.8 * w && x1 - x0 < 1.5 * w, "width");
  assert.ok(y1 - y0 > 0.8 * h && y1 - y0 < 2.2 * h, "height");
  assert.notEqual(s.d, shaper.glyphPath(m));
  const { view: v } = maddView(view("tawassut", "taqlil"), side());
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry, maddSign: true, noBars: MADD_CATS });
  const isB = (g: DrawGlyph) => g.maddB === true;
  const c = clearance(shaper, dl, isB);
  assert.equal(c.n, 18);  // munfaṣil 10, muttaṣil 4 and the plural mīm's ṣilah 4, ishbāʿ = ṭūl
  assert.equal(c.touching, 0);
  // broken input: one sign lowered half a line, into its own word's letters
  const k = dl.glyphs.findIndex(isB);
  const broken = { ...dl, glyphs: dl.glyphs.map((g, i) => (i === k ? { ...g, y: g.y + geometry.lineHeight * 0.25 } : g)) };
  assert.ok(clearance(shaper, broken, isB).touching >= 1);
});

test("the ṭūl sign is centred on the maddah, raised over a dagger alif and moved clear of the plural mīm's ḍammah", { skip: !ok && "no madd data" }, async () => {
  const shaper = await loadShaper(), geometry = madinaGeometry(1040, shaper.upem);
  const { view: v } = maddView(view("tawassut", "taqlil"), side());
  const lay = (x: PageView) => layoutPage(shaper, x, { style: SLICE_STYLE, geometry, maddSign: true, noBars: MADD_CATS });
  // the same page with no word marked for a ṭūl: the maddahs as the font sets them, glyph for glyph
  const bare = { ...v, lines: v.lines.map((l) => (l.type === "text" ? { ...l, items: l.items.map((i) => ({ ...i, maddB: undefined })) } : l)) } as PageView;
  const dl = lay(v), flat = lay(bare);
  assert.equal(dl.glyphs.length, flat.glyphs.length);
  const pairs = dl.glyphs.flatMap((g, i) => (g.maddB ? [{ g, f: flat.glyphs[i] }] : []));
  const up = pairs.map(({ g, f }) => (f.y - g.y) / g.scale);
  const left = pairs.map(({ g, f }) => (f.x - g.x) / (g.scale * (g.sx ?? 1)));   // (`sx`: the line's horizontal scale)
  assert.ok(up.some((d) => Math.abs(d - MAST.lift) < 1e-6));
  const mim = new Set(words(v).flatMap((w) => (((w as { text: string | null }).text ?? "").includes("\u0645\u064f\u06e5") ? [(w as { slot: string }).slot] : [])));
  assert.equal(up.filter((d, i) => mim.has(pairs[i].g.slot!) && Math.abs(d - MAST.mim) < 1e-6).length, 4);
  assert.ok(up.every((d, i) => [0, MAST.lift, ...(mim.has(pairs[i].g.slot!) ? [MAST.mim] : [])].some((x) => Math.abs(d - x) < 1e-6)), up.join(" "));
  assert.ok(left.every((d) => Math.abs(d) < 0.01), left.join(" "));   // (either form stands where the other does: their boxes' middles)
  const isB = (g: DrawGlyph) => g.maddB === true;
  assert.equal(clearance(shaper, dl, isB).touching, 0);
  // broken input: the lift taken off again, the upright back on the small alif (p. 77)
  const p77 = lay(maddView(view("tawassut", "taqlil", 77), side(77)).view);
  assert.ok(clearance(shaper, p77, isB).min >= 20);
  const down = { ...p77, glyphs: p77.glyphs.map((g) => (isB(g) ? { ...g, y: g.y + MAST.lift * g.scale } : g)) };
  assert.ok(clearance(shaper, down, isB).min < 20, `${clearance(shaper, down, isB).min}`);
  // not raised before a hamzah on a wāw (بَلَٰٓؤٞاْ 44:33:6, p. 497), though its dagger alif is under the maddah's letter
  const v2 = maddView(view("tawassut", "taqlil", 497), side(497)).view;
  const at = (x: DrawList) => x.glyphs.find((g) => g.maddB && g.slot === "44:33:6")!;
  const marked = lay(v2), plainly = lay({ ...v2, lines: v2.lines.map((l) => (l.type === "text" ? { ...l, items: l.items.map((i) => ({ ...i, maddB: undefined })) } : l)) } as PageView);
  const k = marked.glyphs.indexOf(at(marked));
  assert.match((words(v2).find((w) => (w as { slot: string }).slot === "44:33:6") as { text: string }).text, /\u0670\u0653|\u0653\u0670/u);
  assert.ok(Math.abs(marked.glyphs[k].y - plainly.glyphs[k].y) < 1e-6);
  assert.ok(clearance(shaper, marked, isB).min >= 20);
  // broken input: the same word with a plain wāw for the hamzah's: the sign is raised
  const bareWaw = lay({ ...v2, lines: v2.lines.map((l) => (l.type === "text" ? { ...l, items: l.items.map((i) => ((i as { slot?: string }).slot === "44:33:6" ? { ...i, text: (i as { text: string }).text.replace("\u0624", "\u0648") } : i)) } : l)) } as PageView);
  // (and a step further, clear of the ḍammatān that then stands beside it)
  const raised = (plainly.glyphs[k].y - at(bareWaw).y) / at(bareWaw).scale;
  assert.ok(raised >= MAST.lift - 1e-6, `${raised}`);
  assert.ok(clearance(shaper, bareWaw, isB).min >= 19, `${clearance(shaper, bareWaw, isB).min}`);
});

test("a sign on a small letter is centred over its ink and clear of it, either form; no other glyph moves", { skip: !ok && "no madd data" }, async () => {
  const shaper = await loadShaper(), geometry = madinaGeometry(1040, shaper.upem), maddah = shaper.glyphOf(0x0653)!;
  // the small high yāʾ under a badal (2:61:52, p. 9) and the small wāw of the plural mīm's ṣilah (2:6:5, p. 3)
  for (const [page, slot, small, badal] of [[9, "2:61:52", 0x06e7, "tawassut"], [9, "2:61:52", 0x06e7, "tul"], [3, "2:6:5", 0x06e5, "tul"]] as const) {
    const { view: v } = maddView(view(badal, "taqlil", page), side(page));
    const lay = () => layoutPage(shaper, v, { style: SLICE_STYLE, geometry, maddSign: true, noBars: MADD_CATS });
    const centre = (g: DrawGlyph, [x0, , x1]: readonly number[]) => g.x + ((x0 + x1) / 2) * g.scale * (g.sx ?? 1);
    /** How far the sign's ink centre is from the small letter's, font units, and their places. */
    const measure = (dl: DrawList) => {
      const c = dl.glyphs.findIndex((g) => g.slot === slot && g.g === shaper.glyphOf(small)), letter = dl.glyphs[c];
      const at = centre(letter, shaper.inkBounds(letter.g));
      const signs = dl.glyphs.flatMap((g, i) => (g.slot === slot && (g.g === maddah || g.maddB) ? [{ i, g, off: (centre(g, g.path ? tulShape(shaper, maddah).box : shaper.inkBounds(g.g)) - at) / g.scale }] : []));
      return { letter, sign: signs.reduce((a, b) => (Math.abs(b.off) < Math.abs(a.off) ? b : a)) };
    };
    const dl = lay(), m = measure(dl), where = `${slot} ${badal}`;
    assert.ok(Math.abs(m.sign.off) < 1, `${where}: ${m.sign.off}`);
    const apart = outlineDist(drawnPolys(shaper, m.sign.g), drawnPolys(shaper, m.letter)) / m.letter.scale;
    assert.ok(apart >= 20, `${where}: ${apart} from its letter`);
    // broken input: the sign where the font sets its maddah, off to the right of the small letter
    SMALL_CENTRED.on = false;
    try {
      const font = lay();
      assert.ok(measure(font).sign.off > 50, `${where}: ${measure(font).sign.off}`);
      // only the signs on small letters differ: the page's other such sign is on its own small letter
      const moved = dl.glyphs.flatMap((g, i) => (g.x !== font.glyphs[i].x || g.y !== font.glyphs[i].y ? [i] : []));
      const smalls = new Set([0x06e5, 0x06e6, 0x06e7].map((cp) => shaper.glyphOf(cp)));
      assert.ok(moved.includes(m.sign.i) && moved.every((i) => (dl.glyphs[i].g === maddah || dl.glyphs[i].maddB) && dl.glyphs.some((o) => o.slot === dl.glyphs[i].slot && smalls.has(o.g))), `${where}: ${moved.map((i) => dl.glyphs[i].slot).join(" ")}`);
    } finally { SMALL_CENTRED.on = true; }
  }
});

/** The words with a square as (slot, field, the letter its range starts on). */
const squares = (v: PageView) => words(v).flatMap((w) => (["thick", "thin"] as const).flatMap((f) => (((w as Record<string, unknown>)[f] as [number, number][]) ?? []).map(([a]) => ({ slot: (w as { slot: string }).slot, f, at: a, letter: Array.from((w as { text: string }).text)[a] }))));

test("the squares' letters: a lām for taghlīẓ, a rāʾ for tarqīq, by the reading chosen, and moved with the maddahs", { skip: !ok && "no madd data" }, async () => {
  const at = async (page: number, choice: Record<string, string> = {}) => readerPage("warsh", page, choice);
  const p4 = squares((await at(4)).madd.view);
  assert.ok(p4.some((s) => s.f === "thick") && p4.some((s) => s.f === "thin"));
  for (const s of p4) assert.equal(s.letter, s.f === "thick" ? "ل" : "ر", s.slot);
  // two places with a choice (wafi 172, 164): the full square comes with the lām's taghlīẓ, the empty one comes with the rāʾ's
  const has = async (page: number, slot: string, choice?: Record<string, string>) => squares((await at(page, choice)).madd.view).filter((s) => s.slot === slot).map((s) => s.f);
  assert.deepEqual(await has(37, "2:233:36"), []);   // (with the badal's qaṣr, his default, the tarqīq alone: budur 50)
  for (const badal of ["tawassut", "tul"]) assert.deepEqual(await has(37, "2:233:36", { badal, imala_ya: "taqlil", "taghliz_lam@2:233:36": "taghliz" }), ["thick"], badal);
  assert.deepEqual(await has(31, "2:200:10"), []);
  assert.deepEqual(await has(31, "2:200:10", { "tarqiq_ra@2:200:10": "tarqiq" }), ["thin"]);
  // 3:72:15 (p59) with the badal's ṭūl: a maddah goes in before the rāʾ and its range moves
  const r = await at(59, { badal: "tul" });
  const s = squares(r.madd.view).find((x) => x.slot === "3:72:15")!;
  assert.equal(s.letter, "ر");
  // broken input: the same index in the word as it came is another letter (a range that had not moved would miss)
  const came = words(r.view).find((w) => (w as { slot: string }).slot === "3:72:15") as { text: string };
  assert.notEqual(Array.from(came.text)[s.at], "ر");
});

test("the squares are drawn only where asked, full under the lām and empty under the rāʾ", { skip: !ok && "no madd data" }, async () => {
  const shaper = await loadShaper(), geometry = madinaGeometry(1040, shaper.upem);
  const v = readerPage("warsh", 4).madd.view;
  const lay = (on: boolean) => layoutPage(shaper, v, { style: SLICE_STYLE, geometry, maddSign: true, noBars: MADD_CATS, squares: on });
  const dl = lay(true), drawn = dl.glyphs.filter((g) => g.mark === "sound");
  assert.deepEqual(drawn.map((g) => `${g.slot} ${g.g}`).sort(), squares(v).map((s) => `${s.slot} ${s.f === "thick" ? SIGN_GLYPH.squareFull : SIGN_GLYPH.square}`).sort());
  // the draw list without them is the page less the squares; broken input: the layout never asked for them draws none
  const off = lay(false);
  assert.equal(off.glyphs.filter((g) => g.mark === "sound").length, 0);
  assert.equal(JSON.stringify(dl.glyphs.filter((g) => g.mark !== "sound")), JSON.stringify(off.glyphs));
});

test("placeSquare: under the letter's middle where it is clear, lower or aside where it is not, nowhere where nothing is", async () => {
  const shaper = await loadShaper(), h = SIGN_SHAPE.side / 2, top = -SOUND_SIGN.top - h;
  // ink to stand in the way: the full square's own outline, scaled
  const [x0, y0, x1, y1] = shaper.inkBounds(SIGN_GLYPH.squareFull);
  const block = (cx: number, cy: number, k: number) => ({ g: SIGN_GLYPH.squareFull, x: cx - ((x0 + x1) / 2) * k, y: cy - ((y0 + y1) / 2) * k, scale: k });
  assert.deepEqual(placeSquare(shaper, 500, []), { x: 500, y: top });
  const low = placeSquare(shaper, 500, [block(500, top, 0.4)])!;
  assert.ok(low.y < top || low.x !== 500);
  // clear of the ink by `clear` on one axis at least
  assert.ok(Math.max(Math.abs(low.x - 500), Math.abs(low.y - top)) >= h * 1.4 + SOUND_SIGN.clear - 1e-6, JSON.stringify(low));
  // broken input: ink over the whole reach leaves no place, and none is made up
  assert.equal(placeSquare(shaper, 500, [block(500, -300, 12)]), null);
});

test("one letter with two lengths (a fixture: the tawassuṭ badal of 53:31:10, p527, moved onto its ṭūl muttasil's letter): the longer sign is drawn, the shorter rule is left, and the sign touches nothing", { skip: !ok && "no madd data" }, async () => {
  const real = side(527);
  const slot = "53:31:10";
  const at = (placed: MaddPlaced[]) => placed.filter((p) => p.slot === slot).map((p) => `${p.cat}:${p.form}`).sort();
  // the data as built gives each rule a letter of its own: no overlap (the broken input of the check below)
  assert.ok(!maddView(view("tawassut", "taqlil", 527), real).placed.some((p) => p.form === "overlap" && p.slot === slot));
  // the fixture: the badal's rows given the muttasil's letter
  const s: MaddSide = { ...real, places: { ...real.places, [slot]: Object.fromEntries(Object.entries(real.places[slot]).map(([t, rows]) => {
    const m = rows.find((x) => x.cat === "muttasil");
    assert.ok(m?.cp, "the word has a placed muttasil");
    return [t, rows.map((x) => (x.cat === "badal" ? { ...x, cp: m!.cp } : x))];
  })) } };
  const { view: v, placed } = maddView(view("tawassut", "taqlil", 527), s);
  assert.deepEqual(at(placed), ["badal:overlap", "muttasil:B"]);
  const shaper = await loadShaper();
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: madinaGeometry(1040, shaper.upem), maddSign: true, noBars: MADD_CATS });
  assert.equal(dl.glyphs.filter((g) => g.maddB && g.slot === slot).length, 1);
  assert.equal(clearance(shaper, dl, (g) => g.maddB === true && g.slot === slot).touching, 0);
});

/** 20:116:5 as the packs have it, its hamzah's alif written by a maddah (`LAM_HAMZAH_ALIF`), and under a badal read with each length. */
const LAM_WORD = "\u0644\u0650\u0623\u0653\u062f\u064e\u0645\u064e";
const lamView = (wajh: string, text = LAM_WORD) => {
  const v = { rules: [{ slot: "20:116:5", cat: "badal", wajh }], lines: [{ type: "text", n: 1, items: [{ t: "word", slot: "20:116:5", text }] }] } as unknown as PageView;
  const side: MaddSide = { alifs: { qasr: 1, tawassut: 2, tul: 3 }, places: { "20:116:5": { [text]: [{ i: 0, cat: "badal", wajh, cp: [2, 4] }] } } };
  return (maddView(v, side).view.lines[0] as unknown as { items: { text: string; maddB?: [number, number][] }[] }).items[0];
};
test("the badal of a lām-alif with a hamzah (20:116:5) is signed as any other: nothing at qaṣr, one maddah at tawassuṭ and at ṭūl, the last marked", async () => {
  const shaper = await loadShaper(), glyph = (c: number) => shaper.glyphOf(c)!;
  const on = (text: string) => pieces(shaper, text).pieces.filter((p) => p.letter === 1);
  const off = (f: () => void) => { LAM_HAMZAH_ALIF.on = false; try { f(); } finally { LAM_HAMZAH_ALIF.on = true; } };
  const maddahs = (w: { text: string }) => on(w.text).filter((p) => p.g === glyph(0x0653));
  assert.equal(maddahs(lamView("qasr")).length, 0);
  for (const wajh of ["tawassut", "tul"]) {
    const w = lamView(wajh), [m, ...more] = maddahs(w), fathah = on(w.text).find((p) => p.g === glyph(0x064e))!;
    assert.ok(m && !more.length);
    assert.ok(m.x < fathah.x, "the sign stands left of the fatḥah, on the alif");
    assert.deepEqual(touches(shaper, w.text, pieces(shaper, w.text).pieces), []);
    assert.deepEqual(w.maddB, wajh === "tul" ? [[2, 5]] : undefined);
    if (w.maddB) assert.ok(m.ch >= 2 && m.ch < 5);
  }
  // broken input: without it qaṣr and tawassuṭ are one text
  off(() => assert.equal(lamView("qasr").text, lamView("tawassut").text));
  assert.notEqual(lamView("qasr").text, lamView("tawassut").text);
  // and the text read out or copied has the one maddah of the spelling
  assert.equal(asSpelt(lamView("tul").text), LAM_WORD);
});
