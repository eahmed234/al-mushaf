/** The signs a dot stood for (ruled 2026-12-17, the diamonds 2026-12-24; layout/signs.ts `SIGN_FORMS`, shape.ts `SIGN_GLYPH`): the
 *  eased hamzah a full diamond, imālah the font's full dot, taqlīl an empty dot, each sign's form from the rule's value; the
 *  ishmām of 12:11:6, which the text writes with the eased hamzah's code point, an empty diamond.
 *  Words from the exported views, the packs and the engine's stop forms (stop_signs_reference.json), none typed here. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DOT, drawnItem, letterIndex, pieces, SIGN_FORMS, taqlilOf, withSignForms, type Item, type PageView, type Piece } from "../src/layout.ts";
import { signFaults } from "./faults.ts";
import { fontGlyph, SIGN_GLYPH } from "../src/shape.ts";
import { resolve } from "../src/pack.ts";
import { loadShaper, loadView, viewFiles } from "../scripts/node.ts";
import { loadPack } from "./packs.ts";

const shaper = await loadShaper();
const forms: [string, number[]][] = JSON.parse(readFileSync(new URL("./stop_signs_reference.json", import.meta.url), "utf8"));
const RX = /ـ[ً-ٰٟۖ-ۭ]*۬[ً-ٰٟۖ-ۭ]*/gu;
const dots = (t: string) => [...t.matchAll(RX)].map((m) => { const s = Array.from(t.slice(0, m.index!)).length; return [s, s + Array.from(m[0]).length] as [number, number]; });
const IMALA = shaper.glyphOf(0x065c)!, DOTG = shaper.glyphOf(0x06ec)!;
const { diamond, diamondLow, diamondOpen, ring } = SIGN_GLYPH;

/** The view's word at `slot`, as the page draws it (its `taqlil` from the rules, `withSignForms`). */
function item(v: PageView, slot: string): Extract<Item, { t: "word" }> {
  const w = withSignForms(v);
  for (const l of w.lines) if (l.type === "text") for (const it of l.items) if (it.t === "word" && it.slot === slot) return drawnItem(it, "gap");
  throw new Error(`${slot} not on page ${v.page} of ${v.rawi}`);
}
const drawItem = (it: Extract<Item, { t: "word" }>) => pieces(shaper, it.text!, undefined, DOT, it.dot, it.taqlil).pieces;
const drawText = (t: string) => pieces(shaper, t, undefined, DOT, dots(t)).pieces;
/** The glyph each code point of `cps` matching `want` is drawn with. */
function signGlyphs(t: string, ps: readonly Piece[], want: (c: string, j: number) => boolean): number[] {
  const cps = Array.from(t);
  return cps.flatMap((c, j) => {
    if (!want(c, j)) return [];
    const lt = letterIndex(cps)[j];
    const q = ps.find((p) => p.ch === j && fontGlyph(shaper, p.g) !== p.g) ?? ps.find((p) => p.ch === j && (p.g === DOTG || p.g === IMALA)) ??
      ps.find((p) => p.letter === lt && (p.g === IMALA || p.g === ring || p.g === diamondLow));
    return q ? [q.g] : [-1];
  });
}
/** Runs `f` with the font's dots (the drawing before the ruling): the broken input. */
function before<T>(f: () => T): T { SIGN_FORMS.on = false; try { return f(); } finally { SIGN_FORMS.on = true; } }

test("the eased hamzah is a diamond in waṣl: over an alif, a wāw, a small alif, under a yāʾ seat; broken input: the font's dot", () => {
  const seen = new Map<string, number>(), texts: string[] = [];
  for (const { rawi, page } of viewFiles()) {
    if (rawi !== "qalun" && rawi !== "warsh" && rawi !== "ibn_wardan") continue;
    for (const l of loadView(rawi, page).lines) if (l.type === "text") for (const it of l.items) {
      if (it.t !== "word" || !it.text?.includes("۬")) continue;
      const cps = Array.from(it.text), lt = letterIndex(cps);
      const ps = drawItem(drawnItem(it, "gap"));
      cps.forEach((c, j) => {
        if (c !== "۬") return;
        const base = cps[lt.indexOf(lt[j])], dag = cps.some((m, k) => lt[k] === lt[j] && m === "ٰ");
        const kind = base === "ي" || base === "ى" ? "yāʾ" : base === "ا" ? "alif" : base === "و" ? "wāw" : base === "ـ" ? "kashida" : dag ? "small alif" : "";
        if (!kind) return;
        const [g] = signGlyphs(it.text!, ps, (_, k) => k === j);
        assert.equal(g, kind === "yāʾ" ? diamondLow : diamond, `${rawi} ${it.slot} ${kind}`);
        seen.set(kind, (seen.get(kind) ?? 0) + 1);
        if (seen.get(kind) === 1) texts.push(it.text!);
      });
    }
  }
  for (const k of ["alif", "wāw", "small alif", "yāʾ", "kashida"]) assert.ok(seen.get(k), `no waṣl word with the dot on a ${k}: ${JSON.stringify([...seen])}`);
  for (const t of texts) {
    const gs = before(() => signGlyphs(t, drawText(t), (c) => c === "\u06ec"));
    assert.ok(gs.length && gs.every((g) => g === DOTG || g === IMALA), `${t}: the font's dot passes as the diamond`);
  }
});

test("the eased hamzah is a diamond in the stop forms: on a kashida, over a wāw or an alif, under a yāʾ seat or a bare alif", () => {
  const kinds: Record<string, RegExp> = { kashida: /ـ[^ـ]*۬/u, "yāʾ": /[يى][ً-ْ]*۬/u, "wāw": /و[ً-ْ]*۬/u, alif: /ا[ً-ْ]*۬/u, "under an alif": /اٜ(?![^ا]*۬)/u };
  for (const [kind, rx] of Object.entries(kinds)) {
    const ws = forms.map(([t]) => t).filter((t) => rx.test(t)).slice(0, 60);
    assert.ok(ws.length, `no stop form with the sign ${kind}`);
    for (const t of ws) {
      const gs = signGlyphs(t, drawText(t), (c, j) => {
        const cps = Array.from(t), lt = letterIndex(cps), base = cps[lt.indexOf(lt[j])];
        return kind === "under an alif" ? c === "ٜ" && base === "ا" && !cps.some((m, k) => lt[k] === lt[j] && m === "۬") : c === "۬";
      });
      for (const g of gs) assert.ok(g === diamond || g === diamondLow, `${kind}: ${t} drawn with glyph ${g}`);
      assert.ok(before(() => signGlyphs(t, drawText(t), (c) => c === "۬" || c === "ٜ")).every((g) => g === DOTG || g === IMALA), `${t}: before`);
    }
  }
});

test("12:11:6: U+06EC on the mīm is the ishmām's sign, an empty diamond, not the eased hamzah's full one", () => {
  let n = 0;
  for (const { rawi, page } of viewFiles()) {
    if (rawi !== "hafs" && rawi !== "warsh") continue;
    const v = loadView(rawi, page);
    for (const l of v.lines) if (l.type === "text") for (const it of l.items) if (it.t === "word" && it.slot === "12:11:6") {
      assert.deepEqual(signGlyphs(it.text!, drawItem(item(v, "12:11:6")), (c) => c === "۬"), [diamondOpen], `${rawi} 12:11:6`);
      n++;
    }
  }
  assert.equal(n, 2, "12:11:6 of Ḥafṣ and Warsh");
  // broken input: a rule that takes every U+06EC for tas-hīl is caught
  const v = loadView("hafs", viewFiles().find((f) => f.rawi === "hafs" && loadView("hafs", f.page).lines.some((l) => l.type === "text" && l.items.some((i) => i.slot === "12:11:6")))!.page);
  const ps = drawItem(item(v, "12:11:6")).map((p) => (p.g === diamondOpen ? { ...p, g: diamond } : p));
  assert.notDeepEqual(signGlyphs(item(v, "12:11:6").text!, ps, (c) => c === "۬"), [diamondOpen]);
  assert.deepEqual(before(() => signGlyphs(item(v, "12:11:6").text!, drawItem(item(v, "12:11:6")), (c) => c === "۬")), [DOTG]);
});

test("2:11:1 at Khalaf's stop: the dot under the alif is a diamond; 53:11:5 at Ḥamzah's stop: diamond over the alif, its imālah a full dot", () => {
  // (the stop forms of 2:11:1: the engine's, U+065C under a bare alif with no U+06EC)
  const under = forms.map(([t]) => t).filter((t) => /^وَاٜ/u.test(t));
  assert.ok(under.length, "no stop form of وَاٜ…");
  for (const t of under) assert.deepEqual(signGlyphs(t, drawText(t), (c) => c === "ٜ"), [diamondLow], t);
  const both = forms.map(([t]) => t).filter((t) => {
    const cps = Array.from(t), lt = letterIndex(cps);
    return cps.some((c, j) => c === "ا" && cps.some((m, k) => lt[k] === lt[j] && m === "۬") && cps.some((m, k) => lt[k] === lt[j] && m === "ٜ"));
  });
  assert.ok(both.length, "no stop form with an alif carrying both U+06EC and U+065C (53:11:5)");
  for (const t of both) {
    const ps = drawText(t), cps = Array.from(t), lt = letterIndex(cps);
    const onAlif = (j: number) => cps[lt.indexOf(lt[j])] === "ا";
    assert.deepEqual(signGlyphs(t, ps, (c, j) => c === "۬" && onAlif(j)), [diamond], t);
    assert.ok(signGlyphs(t, ps, (c, j) => c === "ٜ" && onAlif(j)).every((g) => g === IMALA), `${t}: the imālah under the alif is not a full dot`);
  }
  // broken input: the alif's U+065C taken for tas-hīl whatever else it carries
  const t = both[0], ps = drawText(t).map((p) => (p.g === IMALA ? { ...p, g: diamondLow } : p));
  assert.ok(signGlyphs(t, ps, (c) => c === "ٜ").some((g) => g !== IMALA));
});

test("6:76:5: Warsh's taqlīl both signs empty dots, Khalaf's imālah both full dots; broken input: the values swapped", () => {
  const w = item(loadView("warsh", 137), "6:76:5"), k = item(loadView("khalaf_an_hamzah", 137), "6:76:5");
  const imala = (c: string) => c === "ٜ" || c === "۪";
  const wg = signGlyphs(w.text!, drawItem(w), imala), kg = signGlyphs(k.text!, drawItem(k), imala);
  assert.equal(wg.length, 2); assert.equal(kg.length, 2);
  assert.deepEqual(wg, [ring, ring], "Warsh");
  assert.deepEqual(kg, [IMALA, IMALA], "Khalaf");
  // the value is all that decides: Warsh's word with Khalaf's rule values is drawn with full dots, and the reverse
  const wv = loadView("warsh", 137), kv = loadView("khalaf_an_hamzah", 137);
  const val = (v: PageView) => new Map(v.rules.map((r) => [r.id, r]));
  const rid = (v: PageView) => v.rules.find((r) => r.slot === "6:76:5" && /imala/.test(r.cat))!;
  const swapped = new Map(val(wv)); swapped.set(rid(wv).id, { ...rid(wv), wajh: rid(kv).wajh });
  const raw = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((i) => i.slot === "6:76:5")!;
  assert.equal(taqlilOf(raw(wv), swapped), undefined, "Warsh's word with an imālah value still has taqlīl");
  assert.ok(taqlilOf(raw(kv), new Map([[rid(kv).id, { wajh: rid(wv).wajh }]]))?.length === 2, "Khalaf's word with a taqlīl value has none");
  assert.notDeepEqual(signGlyphs(w.text!, pieces(shaper, w.text!, undefined, DOT, w.dot).pieces, imala), [ring, ring], "the empty dot without taqlil passes");
});

test("an option switched in the app from fatḥ to taqlīl draws the empty dot (Warsh's dhawāt al-yāʾ, page 137)", () => {
  const pack = loadPack("warsh", 137);
  const sign = (choice: Record<string, string>) => {
    const v = resolve(pack, choice), r = v.rules.find((x) => x.cat === "imala_ya")!;
    const it = item(v, r.slot);
    return { slot: r.slot, wajh: r.wajh, gs: signGlyphs(it.text!, drawItem(it), (c) => c === "ٜ" || c === "۪") };
  };
  // (taqlīl there with the badal's tawassuṭ: the page's taḥrīr refuses it with qaṣr, warsh_badal_dhawat_ya)
  const def = sign({}), tq = sign({ imala_ya: "taqlil", badal: "tawassut" });
  assert.equal(def.wajh, "fath"); assert.equal(tq.wajh, "taqlil");
  assert.deepEqual(def.gs, [], `${def.slot}: fatḥ has no sign`);
  assert.deepEqual(tq.gs, [ring], `${tq.slot}: taqlīl is not the empty dot`);
  // broken input: the switched page drawn without its rules' values
  const v = resolve(pack, { imala_ya: "taqlil", badal: "tawassut" });
  const it = drawnItem(v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((i) => i.slot === tq.slot) as Extract<Item, { t: "word" }>, "gap");
  assert.notDeepEqual(signGlyphs(it.text!, drawItem(it), (c) => c === "ٜ"), [ring]);
});

test("the outlines: the empty diamond and the ring are open, the full diamonds and the dot are not; each centred on the dot it replaces", () => {
  for (const [g, base, open] of [[diamond, DOTG, false], [diamondLow, IMALA, false], [diamondOpen, DOTG, true], [ring, IMALA, true]] as const) {
    const [a, b, c, d] = shaper.inkBounds(g), [e, f, h, i] = shaper.inkBounds(base);
    assert.ok(Math.abs((a + c) / 2 - (e + h) / 2) < 0.01 && Math.abs((b + d) / 2 - (f + i) / 2) < 0.01, `${g} centred`);
    assert.equal(shaper.glyphCommands(g).filter((q) => q.type === "M").length, open ? 2 : 1, `${g} ${open ? "has its hole" : "is full"}`);
    assert.equal(fontGlyph(shaper, g), base);
  }
  assert.equal(shaper.glyphCommands(DOTG).filter((q) => q.type === "M").length, 1);
});

test("signFaults over every view word with a sign and every stop form: none the drawing adds", () => {
  const faults = new Map<string, number>(), seen = new Set<string>();
  for (const { rawi, page } of viewFiles()) {
    const v = withSignForms(loadView(rawi, page));
    for (const l of v.lines) if (l.type === "text") for (const it0 of l.items) {
      if (it0.t !== "word" || !it0.text || !/[ٜ۪۬]/u.test(it0.text)) continue;
      const it = drawnItem(it0, "gap"), key = it.text + JSON.stringify(it.taqlil ?? []);
      if (seen.has(key)) continue;
      seen.add(key);
      for (const f of signFaults(shaper, it.text!, drawItem(it))) faults.set(f.kind, (faults.get(f.kind) ?? 0) + 1);
    }
  }
  for (const [t] of forms) for (const f of signFaults(shaper, t, drawText(t))) faults.set(f.kind, (faults.get(f.kind) ?? 0) + 1);
  // (left: the small alif over a yāʾ in waṣl, دِيٰٜرِكُمۡ and its kind, which signsAt takes for a stop form's sign and the
  // font stacks among the yāʾ's own marks: the same with the font's dots, not this ruling's)
  const left = [...faults].filter(([k]) => k !== "small alif / yāʾ");
  assert.deepEqual(left, []);
  // broken input: the diamond swapped in where the round dot was placed (placement measuring the dot's ink, not the
  // outline drawn) is caught on the words where the larger outline needed room or a move
  const swap = (t: string, d: [number, number][] = dots(t)) => before(() => pieces(shaper, t, undefined, DOT, d).pieces).map((p) => {
    const cps = Array.from(t), lt = letterIndex(cps), base = cps[lt.indexOf(p.letter)];
    if (p.g === DOTG && /[اوـ]/u.test(base)) return { ...p, g: diamond };
    if (p.g === DOTG) return { ...p, g: diamond };
    return p;
  });
  const caught = [...seen].map((k) => k.slice(0, k.lastIndexOf("["))).concat(forms.map(([t]) => t))
    .filter((t) => t.includes("\u06ec") && signFaults(shaper, t, swap(t)).length > signFaults(shaper, t, drawText(t)).length);
  assert.ok(caught.length >= 10, `${caught.length} words where the dot's placement with the diamond's outline is caught`);
});
