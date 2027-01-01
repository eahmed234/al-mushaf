/** Every sign a stop form sets that its word did not have (stop_signs_reference.json, made by engine/examples/stop_references.rs
 *  from the rules of a stop: every combination, option and order of every word read with a hamzah) is drawn on its
 *  side of its own letter and with no other glyph's ink within 20 units, measured on the outlines (layout/
 *  `signFaults`): the tas-hīl dot over an alif (ALIF_DOT), a wāw (WAW_DOT), a small alif (SEAT) or a kashida, under a yāʾ
 *  (YA_DOT) or an alif (DOT_BELOW); the small wāw and yāʾ on a kept seat (SMALL_ON_SEAT); the small alif and the round
 *  zero on a kept wāw or yāʾ (SEAT_ZERO). The waṣl words with the dot on an alif are read from the exported views. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DAGGER_IMALA, DOT, IMALA_CLEAR, JOINED_DOT, joinedDots, NO_JOIN, letterIndex, outlinePolys, pieces, signsAt, verticalCut, type Piece } from "../src/layout.ts";
import { signFaults } from "./faults.ts";
import { loadIndopak, loadShaper, loadView, viewFiles } from "../scripts/node.ts";
import { respell } from "../src/indopak.ts";
import { inIndopak } from "./dressed.ts";
import { fontGlyph } from "../src/shape.ts";
/** A piece's glyph as the font's (a sign drawn as an outline of our own, SIGN_FORMS, by the dot it stands in for). */
const fg = (q: { g: number }) => fontGlyph(shaper, q.g);

const shaper = await loadShaper();
const forms: [string, number[]][] = JSON.parse(readFileSync(new URL("./stop_signs_reference.json", import.meta.url), "utf8"));
const DOT_LETTER = /ـ[ً-ٰٟۖ-ۭ]*۬[ً-ٰٟۖ-ۭ]*/gu;
/** The dot letters (a tatweel carrying the dot) of a word, as the views mark them for `pieces`. */
function dots(t: string): [number, number][] {
  const o: [number, number][] = [];
  for (const m of t.matchAll(DOT_LETTER)) {
    const s = Array.from(t.slice(0, m.index!)).length;
    o.push([s, s + Array.from(m[0]).length]);
  }
  return o;
}
const draw = (t: string) => pieces(shaper, t, undefined, DOT, dots(t)).pieces;
/** The font's own drawing, positions as HarfBuzz gives them. */
function raw(text: string): Piece[] {
  const letter = letterIndex(Array.from(text));
  let x = 0;
  return shaper.shapeWord(text).glyphs.map((g) => {
    const p = { g: g.g, x: x + g.dx, y: g.dy, scale: 1, ch: g.cl, letter: letter[g.cl] };
    x += g.ax;
    return p;
  });
}
const kinds = (t: string, ix: readonly number[]) => {
  const cps = Array.from(t);
  return signsAt(cps, letterIndex(cps)).filter((s) => ix.includes(s.sign));
};
const ALIF_DOT = /ا[ً-ْٰۡٓ]*۬/u;
const wasl = new Set<string>(), imalaWasl = new Set<string>();
for (const { rawi, page } of viewFiles()) for (const l of loadView(rawi, page).lines) if (l.type === "text")
  for (const it of l.items) if (it.t === "word" && it.text) {
    if (ALIF_DOT.test(it.text)) wasl.add(it.text);
    if (/[\u065c\u06ea]/u.test(it.text)) imalaWasl.add(it.text);
  }
/** A view's word by its slot (its text in that rāwī's waṣl). */
const viewWord = (rawi: string, page: number, slot: string) => loadView(rawi, page).lines
  .flatMap((l) => ("items" in l ? l.items : []) as { slot?: string; text?: string }[]).find((w) => w.slot === slot)?.text;

test("every sign a stop form sets is on its side of its letter and clear of other ink", () => {
  const n = new Map<string, number>(), bad: string[] = [];
  for (const [t, ix] of forms) {
    for (const s of kinds(t, ix)) n.set(s.kind, (n.get(s.kind) ?? 0) + 1);
    for (const f of signFaults(shaper, t, draw(t), 20, new Set(ix))) bad.push(`${f.kind}: ${f.fault}`);
  }
  for (const k of ["tas-hīl dot / alif", "tas-hīl dot / alif + small alif", "tas-hīl dot / wāw", "tas-hīl dot / yāʾ",
    "tas-hīl dot / kashida", "dot below / alif", "small yāʾ / alif", "small wāw / yāʾ", "small alif / wāw",
    "small alif / yāʾ", "round zero / wāw", "round zero / yāʾ"]) assert.ok((n.get(k) ?? 0) > 0, `no stop form with ${k}`);
  assert.deepEqual(bad, []);
});

test("the dot over an alif, joined, in lām-alif and alone, in the stop forms and in waṣl", () => {
  const stops = forms.filter(([t, ix]) => kinds(t, ix).some((s) => s.kind.startsWith("tas-hīl dot / alif")));
  const joined = stops.filter(([t]) => /[ب-هي][ً-ْٰٓ]*ا[ً-ْٰٓ]*۬/u.test(t));
  const lamAlif = stops.filter(([t]) => /ل[ً-ْ]*ا[ً-ْ]*۬/u.test(t));
  assert.ok(joined.length > 0 && lamAlif.length > 0 && wasl.size > 0);
  for (const [t, ix] of stops) assert.deepEqual(signFaults(shaper, t, draw(t), 20, new Set(ix)), [], t);
  for (const t of wasl) {
    const cps = Array.from(t), only = new Set(cps.flatMap((c, j) => (c === "۬" ? [j] : [])));
    assert.deepEqual(signFaults(shaper, t, draw(t), 20, only), [], t);
  }
});

test("broken input: the font's own dot on a joined alif and on lām-alif, and a sign moved onto its letter, are caught", () => {
  const font = (pred: RegExp) => forms.filter(([t]) => pred.test(t)).map(([t, ix]) => signFaults(shaper, t, raw(t), 20, new Set(ix)));
  // the font sets the dot at the foot of an alif joined to the letter before, and of lām-alif's
  assert.ok(font(/[سمي][ً-ْٰٓ]*ا۬/u).some((f) => f.some((x) => /not above/.test(x.fault))));
  assert.ok(font(/لَا۬/u).some((f) => f.some((x) => /not above/.test(x.fault))));
  // each kind: its sign moved onto its letter's middle, then 10 units from another glyph
  const seen = new Set<string>();
  for (const [t, ix] of forms) for (const s of kinds(t, ix)) {
    if (seen.has(s.kind) || s.kind.endsWith("/ kashida") || s.kind.startsWith("imālah sign")) continue;   // (its own test)
    const ps = draw(t).map((p) => ({ ...p })), o = ps.find((q) => q.ch === s.sign), b = ps.find((q) => q.ch === s.base && q !== o);
    if (!o || !b) continue;
    seen.add(s.kind);
    // onto the letter's highest column, from its foot to its top
    const [bx0, by0, bx1, by1] = shaper.inkBounds(b.g), [ox0, oy0, ox1, oy1] = shaper.inkBounds(o.g);
    const polys = outlinePolys(shaper.glyphCommands(b.g));
    let hx = bx0;
    for (let xx = bx0; xx <= bx1; xx += 5) if (verticalCut(polys, xx)[1] > verticalCut(polys, hx)[1]) hx = xx;
    o.x = b.x + hx - (ox0 + ox1) / 2;
    o.y = s.side === "above" ? b.y + by0 - oy0 : b.y + by1 - oy1;
    assert.ok(signFaults(shaper, t, ps, 20, new Set([s.sign])).some((f) => /not (above|below)/.test(f.fault)), `${s.kind} ${t}`);
    const other = ps.find((q) => q !== o && q !== b && q.letter !== b.letter);
    if (!other) continue;
    const [qx0, , qx1] = shaper.inkBounds(other.g), cx = (qx0 + qx1) / 2;
    o.x = other.x + cx - (ox0 + ox1) / 2;
    o.y = other.y + verticalCut(outlinePolys(shaper.glyphCommands(other.g)), cx)[1] + 10 - oy0;
    assert.ok(signFaults(shaper, t, ps, 20, new Set([s.sign])).some((f) => /within 20/.test(f.fault)), `${s.kind} ${t} near`);
  }
  assert.ok(seen.size >= 10, `${seen.size} kinds broken`);
});

test("a standing dot's vowel: a kasrah wholly below the dot, a ḍammah or fatḥah wholly above, in stop forms and waṣl; the vowel moved across is caught", () => {
  const vowelled = /ـ[ًٌٍَُِ]+۬|ـ۬[ًٌٍَُِ]/u;
  const words = [...forms.map(([t]) => t), ...wasl].filter((t) => vowelled.test(t));
  const standing: string[] = [];
  for (const { rawi, page } of viewFiles()) for (const l of loadView(rawi, page).lines) if (l.type === "text")
    for (const it of l.items) if (it.t === "word" && it.text && vowelled.test(it.text)) standing.push(it.text);
  const all = [...new Set([...words, ...standing])];
  assert.ok(all.some((t) => /ـ۬?ِ|ـِ۬/u.test(t)) && all.some((t) => /ـ۬?ُ|ـُ۬/u.test(t)), "no kasrah and ḍammah on a standing dot");
  const side = /vowel on the wrong side/;
  for (const t of all) assert.ok(!signFaults(shaper, t, draw(t)).some((f) => side.test(f.fault)), t);
  // broken input: each vowel of a standing dot mirrored to the other side of the dot
  let caught = 0;
  for (const t of all.slice(0, 40)) {
    const cps = Array.from(t), dg = shaper.glyphOf(0x06ec), ps = draw(t).map((p) => ({ ...p }));
    for (const o of ps) {
      const c = cps[o.ch]?.codePointAt(0) ?? 0;
      if (c < 0x064b || c > 0x0650) continue;
      const d = ps.find((q) => q.letter === o.letter && fg(q) === dg);
      if (!d) continue;
      const [, dy0, , dy1] = shaper.inkBounds(d.g), [, vy0, , vy1] = shaper.inkBounds(o.g), mid = d.y + (dy0 + dy1) * (d.scale ?? 1) / 2;
      o.y = 2 * mid - (o.y + (vy0 + vy1) / 2) - (vy0 + vy1) / 2;
    }
    if (signFaults(shaper, t, ps).some((f) => side.test(f.fault))) caught++;
  }
  assert.equal(caught, Math.min(40, all.length), "a vowel on the wrong side of its dot passes");
});

test("an eased hamzah with imālah: the standing dot and the imālah sign under it, clear; the sign set over the dot is caught", () => {
  const words = forms.map(([t]) => t).filter((t) => /ـٜ۬/u.test(t));
  assert.ok(words.length >= 8, "no stop form with an eased hamzah and its imālah (رٜـٜ۬ا)");
  const bad = /imālah sign not clear/;
  for (const t of words) assert.deepEqual(signFaults(shaper, t, draw(t)).filter((f) => bad.test(f.fault)), [], t);
  // broken input: the drawing before 2026-12-16, the imālah sign set over the dot as a vowel
  const g = shaper.glyphOf(0x065c), dg = shaper.glyphOf(0x06ec);
  for (const t of words) {
    const ps = draw(t).map((p) => ({ ...p }));
    for (const v of ps) {
      const d = ps.find((q) => q.letter === v.letter && fg(q) === dg);
      if (fg(v) === g && d) v.y = d.y + shaper.inkBounds(d.g)[3] * (d.scale ?? 1) + DOT.vowelGap;
    }
    assert.ok(signFaults(shaper, t, ps).some((f) => bad.test(f.fault)), `${t}: the sign over the dot passes`);
  }
});

test("every imālah sign, in waṣl and in the stop forms: clear of all ink and apart from every other sign", () => {
  const words = [...imalaWasl, "وَنٜـٜٔا", ...forms.map(([t]) => t).filter((t) => /[\u065c\u06ea]/u.test(t))];
  assert.ok(imalaWasl.size >= 1000, `${imalaWasl.size} view words with an imālah sign`);
  const bad = words.flatMap((t) => signFaults(shaper, t, draw(t)).filter((f) => f.kind.startsWith("imālah sign")).map((f) => f.fault));
  assert.deepEqual(bad, []);
});

test("broken input: the imālah signs as drawn before 2026-12-17 (on the rāʾ's tail, two as one) are caught", () => {
  const bad = (t: string, ps: Piece[]) => signFaults(shaper, t, ps).filter((f) => f.kind.startsWith("imālah sign")).map((f) => f.fault);
  // (a letter carrying both a small alif and an imālah sign, in either order: تَرٰٜٓءَا)
  const both = (t: string) => [...t.matchAll(/[^اـ\u064b-\u065f\u0670\u06d6-\u06ed][\u064b-\u065f\u0670\u06d6-\u06ed]*/gu)]
    .some((m) => m[0].includes("\u0670") && m[0].includes("\u065c"));
  const words = [...forms.map(([t]) => t).filter(both), viewWord("khalaf_an_hamzah", 370, "26:61:2"),
    viewWord("khalaf_an_hamzah", 137, "6:76:5"), viewWord("khalaf_an_hamzah", 526, "53:11:5")];
  assert.ok(words.length >= 5 && words.every((t) => t), "the words with a small alif and an imālah sign, or 6:76:5 and 53:11:5, not found");
  for (const t of words) assert.deepEqual(bad(t!, draw(t!)), [], t);
  DAGGER_IMALA.on = false; IMALA_CLEAR.on = false;
  try {
    for (const t of words) assert.ok(bad(t!, draw(t!)).some((f) => /ink|another imālah sign/.test(f)), `${t}: the drawing before passes`);
  } finally { DAGGER_IMALA.on = true; IMALA_CLEAR.on = true; }
  // in each stop form with two imālah signs (رٜـٜ۬ا), the one to the right moved 20 units from the other
  const g = shaper.glyphOf(0x065c)!, two = forms.map(([t]) => t).filter((t) => (t.match(/\u065c/gu) ?? []).length === 2);
  assert.ok(two.length >= 8, `${two.length} stop forms with two imālah signs`);
  for (const t of two) {
    const ps = draw(t).map((p) => ({ ...p })), [a, b] = ps.filter((q) => fg(q) === g).sort((p, q) => p.x - q.x);
    const [x0, , x1] = shaper.inkBounds(a.g);
    b.x = a.x + (x1 - x0) + 20; b.y = a.y;
    assert.ok(bad(t, ps).some((f) => /another imālah sign/.test(f)), `${t}: two signs 20 apart pass`);
  }
});

test("the room made for an imālah sign never cuts a joined stroke; the wide gap used inside one (وَنٜـٜٔا) is caught", () => {
  // the letters whose join to the next one is pulled apart against the same word drawn without the rule
  const cut = (t: string) => {
    const letter = letterIndex(Array.from(t)), cps = Array.from(t);
    const on = draw(t); IMALA_CLEAR.on = false;
    const off = (() => { try { return draw(t); } finally { IMALA_CLEAR.on = true; } })();
    const at = (ps: Piece[], l: number) => ps.find((q) => q.letter === l && !/\p{M}/u.test(cps[q.ch] ?? ""))?.x;
    const out: number[] = [];
    if (/ـ[^ـ]*\u06ec/u.test(t)) return out;   // (a standing dot's slot is open by design)
    for (let l = 0; l < Math.max(...letter); l++) {
      if (NO_JOIN.test(cps[letter.indexOf(l)])) continue;
      let n = l + 1;   // (a kashida may have no glyph of its own: the next letter drawn)
      while (n < Math.max(...letter) && at(on, n) === undefined) n++;
      const [a, c, d, e] = [at(on, l), at(on, n), at(off, l), at(off, n)];
      if ([a, c, d, e].every((v) => v !== undefined) && Math.abs((a! - c!) - (d! - e!)) > 1) out.push(l);
    }
    return out;
  };
  const words = [...imalaWasl, "وَنٜـٜٔا"];   // (17:83:6 as the model has it: the exported views can be older)
  assert.deepEqual(words.filter((t) => cut(t).length), []);
  const was = IMALA_CLEAR.joined; IMALA_CLEAR.joined = 150;
  try { assert.ok(words.some((t) => cut(t).length), "a joined stroke pulled apart passes"); } finally { IMALA_CLEAR.joined = was; }
});

test("al-lāʾī's eased hamzah: a kashida joins the lām to the yāʾ, the dot on it, its kasrah under it, in both scripts", async () => {
  const joined = (t: string) => joinedDots(Array.from(t), letterIndex(Array.from(t))).size > 0;
  // Abū Jaʿfar's two on their pages (33:4:12, 58:2:12, 65:4:1, 65:4:12), and the stop forms (theirs, and Ḥamzah's)
  const views = ["ibn_wardan", "ibn_jammaz"].flatMap((rawi) => [418, 542, 558].map((page) => loadView(rawi, page)));
  const stops = forms.map(([t]) => t).filter(joined);
  const words = (vs: typeof views) => vs.flatMap((v) => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])))
    .flatMap((i) => (i.t === "word" && i.text && joined(i.text) ? [i.text] : []));
  for (const [script, sh, texts] of [["madinah", shaper, [...words(views), ...stops]],
    ["indopak", await loadIndopak(), [...words(views.map((v) => inIndopak(v))), ...stops.map((t) => respell(t).text)]]] as const) {
    assert.ok(words(views).length >= 8 && stops.length >= 8 && texts.length >= 16, `${script}: ${texts.length} words`);
    const faults = (t: string) => signFaults(sh, t, pieces(sh, t, undefined, DOT, dots(t)).pieces).map((f) => f.fault);
    for (const t of texts) assert.deepEqual(faults(t), [], `${script} ${t}`);
    // broken input: the dot alone between two letters that do not join, as every other standing dot
    JOINED_DOT.on = false;
    try {
      for (const t of texts) assert.ok(faults(t).some((f) => /no kashida under the dot/.test(f)), `${script} ${t}: a dot between two letters passes`);
    } finally { JOINED_DOT.on = true; }
  }
});
