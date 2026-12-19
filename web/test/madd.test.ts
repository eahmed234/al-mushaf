/** The madd signs (src/madd.ts; ruled 2026-12-04): the view's madd places rewritten by their length (qaṣr no maddah,
 *  tawassuṭ the maddah, ṭūl the second form), from the madd data (render/madd_data.py, built to build/madd_data and served
 *  as the site serves it: `MaddData.side` of the pack page, the reader's own source). Needs build/pack and build/madd_data. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { layoutPage, shapesOf, type DrawGlyph, type PageView } from "../src/layout.ts";
import { clearance } from "../src/madd_check.ts";
import { madinaGeometry } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { slimCatalogue } from "../src/publish.ts";
import { pageChoice, resolve } from "../src/pack.ts";
import { wholeChoice } from "../src/options.ts";
import { formOf, MADD_CATS, MADDAH, maddView, type MaddPlaced, type MaddSide } from "../src/madd.ts";
import { BOAT_LIFT, flatten, GEN_PLAIN, GEN_PLAIN3, polyPath, ROUND3, spanAt, type Pt } from "../src/madd_shapes.ts";
import { loadShaper, REPO } from "../scripts/node.ts";
import { loadPack } from "./packs.ts";
import { MaddData } from "../src/madd_data.ts";
import { builtMadd, servedMadd } from "./madd_built.ts";

const ok = builtMadd();
const data = new MaddData(ok ? servedMadd("warsh", [3, 497]).get : async () => { throw new Error("no built data"); });
/** The side data of a Warsh page: the published one, the page's rows for every wajh its words take. */
const side = async (page = 3): Promise<MaddSide> => {
  const r = await data.side(loadPack("warsh", page));
  assert.equal(r.kind, "ok", `page ${page}`);
  return (r as { side: MaddSide }).side;
};
const view = (badal: string, ya: string, page = 3): PageView => {
  const cat = slimCatalogue(JSON.parse(readFileSync(join(REPO, "build/pack/options/warsh.json"), "utf8")));
  const pack = loadPack("warsh", page);
  return resolve(pack, pageChoice(pack, wholeChoice(cat, { badal, imala_ya: ya, madd_arid: "ishba" })).choice);
};
const words = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).filter((i) => i.t === "word");

test("lengths only from the decision's numbers", () => {
  const al = { qasr: 1, tawassut: 2, tul: 3 };
  assert.equal(formOf(al, "badal", "qasr"), "none");
  assert.equal(formOf(al, "badal", "tawassut"), "A");
  assert.equal(formOf(al, "badal", "tul"), "B");
  assert.equal(formOf(al, "munfasil", "ishba"), null);
  assert.equal(formOf(al, "madd_arid", "tawassut"), null);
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
    const { view: v, placed } = maddView(before, await side());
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

test("broken inputs: the check catches a sign one letter off and a qaṣr read as tawassuṭ", { skip: !ok && "no madd data" }, async () => {
  const { view: v, placed } = maddView(view("tawassut", "taqlil"), await side());
  const off = placed.map((p) => (p.cp ? { ...p, cp: [p.cp[1], p.cp[1] + 1] as [number, number] } : p));
  assert.ok(faults(v, off, "A").length >= 5);
  const q = maddView(view("qasr", "fath"), await side());
  assert.ok(faults(q.view, q.placed, "A").length >= 5);
});

test("the forms: off by default, bars of the madd kinds dropped, a doubled B is two maddah glyphs", { skip: !ok && "no madd data" }, async () => {
  const shaper = await loadShaper();
  const geometry = madinaGeometry(1040, shaper.upem);
  const m = shaper.glyphOf(0x0653);
  const { view: v, placed } = maddView(view("tul", "taqlil"), await side());
  const nB = placed.filter((p) => p.form === "B").length;  // badal ṭūl 9, munfaṣil 10, muttaṣil 4 (ishbāʿ is ṭūl)
  assert.equal(nB, 23);
  const count = (dl: ReturnType<typeof layoutPage>) => dl.glyphs.filter((g) => g.g === m).length;
  const plain = layoutPage(shaper, v, { style: SLICE_STYLE, geometry });
  const dbl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry, maddForm: "double", noBars: MADD_CATS });
  const heavy = layoutPage(shaper, v, { style: SLICE_STYLE, geometry, maddForm: "tick", noBars: MADD_CATS });
  assert.equal(count(dbl), count(plain) + nB);
  assert.equal(heavy.glyphs.filter((g) => g.path && g.maddB).length, nB);
  assert.ok(plain.glyphs.every((g) => !g.path && !g.maddB));
  assert.ok(dbl.decorations.every((d) => d.kind !== "bar" || !MADD_CATS.has(d.label.split(":")[0])));
});

test("form B candidates: each a shape of its own near the maddah's size; the clearance check catches a sign on the line above", { skip: !ok && "no madd data" }, async () => {
  const shaper = await loadShaper();
  const geometry = madinaGeometry(1040, shaper.upem);
  const m = shaper.glyphOf(0x0653)!;
  const [, , w, h] = shaper.inkBounds(m);
  const shapes = shapesOf(shaper, m);
  for (const [id, s] of Object.entries(shapes)) {
    const [x0, y0, x1, y1] = s.box;
    assert.ok(x1 - x0 > 0.8 * w && x1 - x0 < 1.5 * w, `${id} width`);
    assert.ok(y1 - y0 > 0.8 * h && y1 - y0 < 2.2 * h, `${id} height`);
    assert.notEqual(s.d, shaper.glyphPath(m));
  }
  const { view: v } = maddView(view("tawassut", "taqlil"), await side());
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry, maddForm: "head", noBars: MADD_CATS });
  const isB = (g: DrawGlyph) => g.maddB === true;
  const c = clearance(shaper, dl, isB);
  assert.equal(c.n, 14);  // munfaṣil 10 and muttaṣil 4, ishbāʿ = ṭūl
  assert.equal(c.touching, 0);
  // broken input: one sign lowered half a line, into its own word's letters
  const k = dl.glyphs.findIndex(isB);
  const broken = { ...dl, glyphs: dl.glyphs.map((g, i) => (i === k ? { ...g, y: g.y + geometry.lineHeight * 0.25 } : g)) };
  assert.ok(clearance(shaper, broken, isB).touching >= 1);
});

const inPoly = (p: Pt, poly: readonly Pt[]): boolean => {
  let c = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i], [xj, yj] = poly[j];
    if ((yi > p[1]) !== (yj > p[1]) && p[0] < ((xj - xi) * (p[1] - yi)) / (yj - yi) + xi) c = !c;
  }
  return c;
};
/** Ink cells (3 units) of outline `d` (a union of closed pieces) over the maddah's frame. */
function cells(d: string): Set<string> {
  const P = flatten(d), out = new Set<string>();
  for (let x = -20; x < 520; x += 3) for (let y = -20; y < 280; y += 3) if (P.some((p) => inPoly([x, y], p))) out.add(`${x},${y}`);
  return out;
}

test("round 3: the nib model writes the font's maddah, round 1's does not; lined and twin keep the maddah whole and add above it, wajib and hollow are heavier and larger, long only draws it out", async () => {
  const shaper = await loadShaper();
  const m = shaper.glyphOf(0x0653)!;
  const [, , w, h] = shaper.inkBounds(m);
  const font = cells(shaper.glyphPath(m));
  const off = (d: string) => { const g = cells(d); return [...font].filter((c) => !g.has(c)).length + [...g].filter((c) => !font.has(c)).length; };
  assert.ok(off(GEN_PLAIN3) < 0.12 * font.size, `nib model off by ${off(GEN_PLAIN3)} of ${font.size} cells`);
  // broken input: round 1's stroke model (its heel's inner corner folded, its foot a hairline) is far off the font's
  assert.ok(off(GEN_PLAIN) > 0.2 * font.size);
  const sh = shapesOf(shaper, m);
  const F = flatten(shaper.glyphPath(m));
  /** Cells `d` adds to the font's maddah that are not over its back (under it, or inside its own ink's x span
   *  below its top), and the cells of the font's maddah it lacks. */
  const fault = (d: string) => {
    const g = cells(d);
    const added = [...g].filter((c) => !font.has(c)).map((c) => c.split(",").map(Number));
    return { lost: [...font].filter((c) => !g.has(c)).length, added: added.length,
      under: added.filter(([x, y]) => y <= (spanAt(F, Math.max(1, Math.min(w - 1, x)))?.[1] ?? 0) - 4).length };
  };
  for (const id of ["lined", "twin"] as const) {
    const f = fault(sh[id].d);
    assert.equal(f.lost, 0, `${id} keeps the maddah`);
    assert.ok(f.added > 0.25 * font.size, `${id} adds a stroke`);
    assert.equal(f.under, 0, `${id} adds only over the back`);
    assert.equal(sh[id].cx, w / 2, `${id} keeps the maddah where the font put it`);
  }
  // broken input: lined turned over (its hairline under the maddah) is caught
  const flipped = sh.lined.d.replace(/(-?[\d.]+) (-?[\d.]+)/g, (_, x, y) => `${x} ${156 - +y}`);
  assert.ok(fault(flipped).under > 0);
  // wajib: heavier (more ink) and its foot lower; hollow: larger, and less ink than its own outline filled
  assert.ok(cells(sh.wajib.d).size > 1.5 * font.size && sh.wajib.box[1] < -30, "wajib: heavier, a barb");
  // (hollow: no ink at the middle of its body, where the font's maddah scaled as it is would have ink)
  const [lo, hi] = spanAt(F, w / 2)!, mid: Pt = [w / 2, ((lo + hi) / 2) * 1.5];
  const inked = (d: string) => flatten(d).some((p) => inPoly(mid, p));
  assert.ok(sh.hollow.box[2] - sh.hollow.box[0] > 1.15 * w && !inked(sh.hollow.d), "hollow: larger, open");
  // broken input: the same outline filled
  assert.ok(inked(polyPath(F[0].map(([x, y]) => [w / 2 + (x - w / 2) * 1.15, y * 1.5] as Pt))));
  const [x0, y0, x1, y1] = sh.long.box;
  assert.ok(x1 - x0 > 1.2 * w && Math.abs(y1 - y0 - h) < 1, "long: longer, no taller");
  assert.ok(sh.deep.box[3] > 1.4 * h && sh.deep.box[1] > -2, "deep: taller upward only");
  // (the word is cut from the font's letters, the mīm and the dāl: the dāl taller than the maddah)
  assert.ok(sh.word.box[3] - sh.word.box[1] > 1.2 * h && flatten(sh.word.d).length >= 2);
  // broken input: a shaper that cannot shape the word gives the plain maddah for it, and the check above would fail
  const bare = shapesOf({ glyphPath: (g: number) => shaper.glyphPath(g), inkBounds: (g: number) => shaper.inkBounds(g) }, m);
  assert.ok(bare.word.box[3] - bare.word.box[1] < 1.05 * h);
  assert.deepEqual([...ROUND3].sort(), ["deep", "hollow", "lined", "long", "twin", "wajib", "word"]);
});

test("a shape that keeps the font's maddah is drawn with the maddah where the font put it", { skip: !ok && "no madd data" }, async () => {
  const shaper = await loadShaper();
  const geometry = madinaGeometry(1040, shaper.upem);
  const m = shaper.glyphOf(0x0653)!;
  const { view: v } = maddView(view("tawassut", "taqlil"), await side());
  const xs = (form: "lined" | "double") => layoutPage(shaper, v, { style: SLICE_STYLE, geometry, maddForm: form, noBars: MADD_CATS })
    .glyphs.filter((g) => g.maddB && (g.path || g.g === m)).map((g) => g.x);
  // "double" draws its copy at the maddah's own x: lined's (the font's maddah kept whole) must be the same
  const a = xs("double"), b = xs("lined");
  assert.equal(a.length, b.length);
  assert.ok(a.every((x, i) => Math.abs(x - b[i]) < 1e-6));
  // broken input: lined without its anchor is centred on its own box, which the hairline widens to the left
  const sh = shapesOf(shaper, m).lined;
  assert.notEqual((sh.box[0] + sh.box[2]) / 2, sh.cx);
});

test("boat is raised over a dagger alif, so its upright does not stand on the small alif", { skip: !ok && "no madd data" }, async () => {
  const shaper = await loadShaper();
  const geometry = madinaGeometry(1040, shaper.upem);
  const { view: v } = maddView(view("tawassut", "taqlil"), await side());
  const isB = (g: DrawGlyph) => g.maddB === true;
  const lay = (form: "boat" | "head") => layoutPage(shaper, v, { style: SLICE_STYLE, geometry, maddForm: form, noBars: MADD_CATS });
  const boat = lay("boat"), flat = lay("head").glyphs.filter(isB);  // "head" has no lift: where the maddah itself sits
  const bs = boat.glyphs.filter(isB);
  assert.equal(bs.length, flat.length);
  const lifted = bs.filter((g, i) => Math.abs(flat[i].y - g.y - BOAT_LIFT * g.scale) < 1e-6);
  const kept = bs.filter((g, i) => Math.abs(flat[i].y - g.y) < 1e-6);
  assert.ok(lifted.length >= 1);  // ٱلۡأٓخِرِ's kind has none; 2:7:7 has the small alif
  assert.equal(lifted.length + kept.length, bs.length);
  const c = clearance(shaper, boat, isB);
  assert.equal(c.touching, 0);
  assert.ok(c.min >= 20, `closest ${c.min}`);
  // broken input: the lift taken off again, the sign back on the small alif
  const broken = { ...boat, glyphs: boat.glyphs.map((g) => (lifted.includes(g) ? { ...g, y: g.y + BOAT_LIFT * g.scale } : g)) };
  assert.ok(clearance(shaper, broken, isB).min < 12);
  // not before a hamzah on a wāw (بَلَٰٓؤٞاْ 44:33:6, p. 497): raised there it meets the wāw's tanwīn (the broken input)
  const v2 = maddView(view("tawassut", "taqlil", 497), await side(497)).view;
  const p497 = layoutPage(shaper, v2, { style: SLICE_STYLE, geometry, maddForm: "boat", noBars: MADD_CATS });
  assert.ok(clearance(shaper, p497, isB).min >= 20);
  const raised = { ...p497, glyphs: p497.glyphs.map((g) => (isB(g) ? { ...g, y: g.y - BOAT_LIFT * g.scale } : g)) };
  assert.ok(clearance(shaper, raised, isB).min < 5);
});

test("one letter with two lengths (a fixture: the tawassuṭ badal of 53:31:10, p527, moved onto its ṭūl muttasil's letter): the longer sign is drawn, the shorter rule is left, and the sign touches nothing", { skip: !ok && "no madd data" }, async () => {
  const d527 = new MaddData(servedMadd("warsh", [527]).get);
  const r = await d527.side(loadPack("warsh", 527));
  assert.equal(r.kind, "ok");
  const real = (r as { side: MaddSide }).side;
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
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: madinaGeometry(1040, shaper.upem), maddForm: "boat", noBars: MADD_CATS });
  assert.equal(dl.glyphs.filter((g) => g.maddB && g.slot === slot).length, 1);
  assert.equal(clearance(shaper, dl, (g) => g.maddB === true && g.slot === slot).touching, 0);
});
