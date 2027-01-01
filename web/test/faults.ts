/** What is wrong with the signs of a word as drawn, for the tests: the sakt's sīn, the dot on a seat, the signs a stop form sets. */
import { SMALL_SIN, TATWEEL, MARK, PAUSE, letterIndex, ALIF, IMALA, NO_JOIN } from "../src/layout/chars.ts";
import { inkMeets } from "../src/layout/glyphs.ts";
import { SAKT } from "../src/layout/sakt.ts";
import { seatLetters, wawDots, seatSmalls, signsAt, IMALA_CLEAR, joinedDots, fullHamzah, HAMZAH_PLACE } from "../src/layout/seats.ts";
import type { Piece } from "../src/layout/types.ts";
import { LOW_VOWELS } from "../src/layout/word.ts";
import { type Shaper, fontGlyph } from "../src/shape.ts";

/** A word's drawn sakt signs checked (web/test/sakt_sign.test.ts): every small sīn the word's pieces carry at `SAKT.scale`
 *  must stand over its own letter (centred on the letter's tallest glyph, its body: not its dots) and keep `clear` (`min`) units from every mark
 *  of another letter and every pause sign, boxes measured. Returns what fails, else null. */
export function saktFault(shaper: Pick<Shaper, "inkBounds" | "glyphOf">, text: string, ps: readonly Piece[],
  min = SAKT.clear - 0.5): string | null {
  const cps = Array.from(text);
  const sinG = shaper.glyphOf(SMALL_SIN), tw = shaper.glyphOf(TATWEEL);
  const sins = ps.filter((q) => q.g === sinG && q.scale !== 1);
  const box = (q: Piece) => { const [a, b, c, d] = shaper.inkBounds(q.g); return [q.x + a * q.scale, q.y + b * q.scale, q.x + c * q.scale, q.y + d * q.scale]; };
  for (const q of sins) {
    const [x0, y0, x1, y1] = box(q);
    const own = ps.filter((o) => o.letter === q.letter && o.g !== sinG && o.g !== tw && !MARK.test(cps[o.ch]));
    const base = own.reduce<Piece | undefined>((m, o) => (!m || box(o)[3] - box(o)[1] > box(m)[3] - box(m)[1] ? o : m), undefined);
    if (base) {
      const [b0, , b1] = box(base);
      if (Math.abs((x0 + x1) / 2 - (b0 + b1) / 2) > 1) return `${text}: the sīn of letter ${q.letter} is off its letter`;
    }
    for (const o of ps) {
      if (o === q || !MARK.test(cps[o.ch]) || (o.letter === q.letter && !PAUSE.test(cps[o.ch]))) continue;
      const [a0, b0, a1, b1] = box(o);
      const dx = Math.max(a0 - x1, x0 - a1), dy = Math.max(b0 - y1, y0 - b1);
      if (Math.max(dx, dy) < min) return `${text}: the sīn of letter ${q.letter} within ${Math.round(Math.max(dx, dy))} units of ${cps[o.ch]} (letter ${o.letter})`;
    }
  }
  return null;
}

/** A word's small alif with the tas-hīl dot as drawn (SEAT), checked: on an alif, the dot above the alif (its ink's
 *  centre over the alif's ink) and the small alif after it (left of the alif's ink); on another letter, the small alif's
 *  foot on the line and the dot above it, centred; the dot overlapping no other glyph's box. Returns what fails, else
 *  null. */
export function seatFault(shaper: Pick<Shaper, "inkBounds">, text: string, ps: readonly Piece[]): string | null {
  const cps = Array.from(text);
  const box = (q: Piece) => { const [a, b, c, d] = shaper.inkBounds(q.g); return [q.x + a * q.scale, q.y + b * q.scale, q.x + c * q.scale, q.y + d * q.scale]; };
  for (const [lt, s] of seatLetters(cps, letterIndex(cps))) {
    const dot = ps.find((q) => q.ch === s.dot), dagger = ps.find((q) => q.ch === s.dagger);
    const onAlif = cps[s.base].codePointAt(0) === ALIF;
    const seat = onAlif ? ps.find((q) => q.ch === s.base) : dagger;
    if (!dot || !dagger || !seat) return `${text}: letter ${lt} lacks its dot, small alif or seat`;
    const [d0, e0, d1] = box(dot), [s0, t0, s1, t1] = box(seat);
    if (e0 < t1) return `${text}: the dot of letter ${lt} is not above its ${onAlif ? "alif" : "small alif"}`;
    if ((d0 + d1) / 2 < s0 || (d0 + d1) / 2 > s1) return `${text}: the dot of letter ${lt} is off its ${onAlif ? "alif" : "small alif"}`;
    if (onAlif && box(dagger)[2] > s0 + 1) return `${text}: the small alif of letter ${lt} is not after its alif`;
    if (!onAlif && Math.abs(t0) > 1) return `${text}: the small alif of letter ${lt} is not on the line`;
    for (const o of ps) {
      if (o === dot) continue;
      const [a0, b0, a1, b1] = box(o);
      if (a1 > d0 && a0 < box(dot)[2] && b1 > e0 && b0 < box(dot)[3]) return `${text}: the dot of letter ${lt} overlaps glyph ${o.g}`;
    }
  }
  return null;
}

/** A word's tas-hīl dots on a wāw as drawn (on the hamzah's place, HAMZAH_PLACE), checked by `signFaults`: above the
 *  wāw, within `near` of where the font sets ؤ's hamzah, no other ink within 20 units. Returns the first fault, else null. */
export function wawFault(shaper: Pick<Shaper, "inkBounds" | "glyphCommands" | "glyphOf" | "shapeWord">, text: string, ps: readonly Piece[]): string | null {
  const cps = Array.from(text), only = new Set(wawDots(cps, letterIndex(cps)).map((s) => s.dot));
  return signFaults(shaper, text, ps, 20, only)[0]?.fault ?? null;
}

/** A word's small letters over kept seats as drawn (HAMZAH_PLACE), checked the same way. */
export function seatSmallFault(shaper: Pick<Shaper, "inkBounds" | "glyphCommands" | "glyphOf" | "shapeWord">, text: string, ps: readonly Piece[]): string | null {
  const cps = Array.from(text), only = new Set(seatSmalls(cps, letterIndex(cps)).map((s) => s.small));
  return signFaults(shaper, text, ps, 20, only)[0]?.fault ?? null;
}
/** Each sign of `signsAt` as drawn: on its side of its letter's glyph (above: its ink's bottom over the letter's top;
 *  below: its top under the letter's foot, the baseline for a yāʾ's tooth) and no other glyph's ink within `clear` (by
 *  the outlines). Returns the faults, each with its kind. */
export function signFaults(shaper: Pick<Shaper, "inkBounds" | "glyphCommands" | "glyphOf" | "shapeWord">, text: string, ps: readonly Piece[],
  clear = 20, only?: ReadonlySet<number>): { kind: string; fault: string }[] {
  const cps = Array.from(text), letter = letterIndex(cps), out: { kind: string; fault: string }[] = [];
  const box = (q: Piece) => { const [a, b, c, d] = shaper.inkBounds(q.g); return [q.x + a * q.scale, q.y + b * q.scale, q.x + c * q.scale, q.y + d * q.scale]; };
  for (const s of signsAt(cps, letter)) {
    if (only && !only.has(s.sign)) continue;
    const g = s.kind.startsWith("tas-hīl dot / yāʾ") ? shaper.glyphOf(IMALA) : shaper.glyphOf(cps[s.sign].codePointAt(0)!);
    // (its own glyph: a ZWNJ around a standing dot maps to the dot's code point too, and draws nothing)
    const inked = (q: Piece) => { const [a0, b0, a1, b1] = shaper.inkBounds(q.g); return a1 > a0 && b1 > b0; };
    // (a sign drawn as an outline of our own, SIGN_FORMS, is found by the font's glyph it stands in for)
    const fg = (q: Piece) => fontGlyph(shaper, q.g);
    const o = s.kind.startsWith("imālah sign") ? ps.find((q) => q.letter === letter[s.sign] && fg(q) === shaper.glyphOf(IMALA)) :
      ps.find((q) => q.ch === s.sign && fg(q) === g) ?? ps.find((q) => q.ch === s.sign && inked(q)) ??
      ps.find((q) => q.letter === letter[s.sign] && fg(q) === g);
    const b = ps.find((q) => q.ch === s.base && q !== o);
    if (!o && b && s.kind.endsWith("/ kashida")) continue;   // ـٰ: the font draws the small alif alone, on the line, as its base
    if (!o && cps.some((m, k) => letter[k] === letter[s.sign] && m === "\u0653")) continue;   // ٰٓ: one glyph, the font's
    if (o && s.kind.startsWith("imālah sign")) {   // (its letter's glyph may be a kashida's slot: not needed)
      const [x0, y0, x1, y1] = box(o);
      // IMALA_CLEAR: clear of all other ink, apart from every other sign
      const C = IMALA_CLEAR.clear - 1, A = IMALA_CLEAR.apart - 1, ig = shaper.glyphOf(IMALA);
      const hit = ps.find((q) => q !== o && fg(q) !== ig && inkMeets(shaper, q, x0 - C, x1 + C, y0 - C, y1 + C));
      if (hit) out.push({ kind: s.kind, fault: `${text}: within ${C + 1} of ${hit.letter === letter[s.sign] ? "its letter's" : "another letter's"} ink` });
      for (const v of ps) {
        if (v === o || fg(v) !== ig) continue;
        const D = NO_JOIN.test(cps[letter.indexOf(Math.min(v.letter, letter[s.sign]))]) ? A : IMALA_CLEAR.joined - 1;
        if (inkMeets(shaper, v, x0 - D, x1 + D, y0 - D, y1 + D)) { out.push({ kind: s.kind, fault: `${text}: within ${D} of another imālah sign` }); break; }
      }
      continue;
    }
    if (!o || !b) { out.push({ kind: s.kind, fault: `${text}: no sign or no letter` }); continue; }
    const [x0, y0, x1, y1] = box(o);
    // the letter's ink in the sign's columns: none may reach above the sign's foot (above), below its top (below)
    if (s.kind === "tas-hīl dot / kashida")   // the standing dot's vowel: a kasrah wholly below it, any other wholly above
      for (const v of ps) {
        const vc = cps[v.ch]?.codePointAt(0) ?? 0;
        if (v === o || v.letter !== letter[s.sign] || vc < 0x064b || vc > 0x0650) continue;
        const [, vy0, , vy1] = box(v);
        if (LOW_VOWELS.has(vc) ? vy1 >= y0 : vy0 <= y1) out.push({ kind: s.kind, fault: `${text}: its vowel on the wrong side of the dot` });
      }
    // al-lāʾī's (JOINED_DOT): a drawn kashida under the dot from the yāʾ to the lām, the dot's vowel under the stroke
    if (s.kind === "tas-hīl dot / kashida" && joinedDots(cps, letter).has(letter[s.sign])) {
      const lt = letter[s.sign], stroke = ps.filter((q) => q.letter === lt && fg(q) === shaper.glyphOf(TATWEEL) && inked(q)).map(box);
      const yaa = ps.filter((q) => q.letter === lt + 1 && !q.over && inked(q)).map(box), lam = ps.filter((q) => q.letter === lt - 1 && !q.over && inked(q)).map(box);
      const mid = (x0 + x1) / 2, under = stroke.find(([a, , c, d]) => a < mid && c > mid && d < y0);
      if (!under || !yaa.some((q) => q[2] >= under[0] - 1) || !lam.some((q) => q[0] <= under[2] + 1)) out.push({ kind: s.kind, fault: `${text}: no kashida under the dot joining the lām to the yāʾ` });
      else for (const v of ps) if (LOW_VOWELS.has(cps[v.ch]?.codePointAt(0) ?? 0) && v.letter === lt && box(v)[3] >= under[1])
        out.push({ kind: s.kind, fault: `${text}: its vowel not under the kashida` });
    }
    if (s.kind === "tas-hīl dot / kashida")   // its imālah sign: under it, `clear` units below its ink at least
      for (const v of ps) {
        if (v === o || v.letter !== letter[s.sign] || cps[v.ch]?.codePointAt(0) !== 0x065c) continue;
        const [, , , vy1] = box(v);
        if (vy1 > y0 - clear) out.push({ kind: s.kind, fault: `${text}: its imālah sign not clear under the dot` });
      }
    // a sign for a hamzah on its kept seat (HAMZAH_PLACE): within `near` of where the font sets the full hamzah
    if (/^(tas-hīl dot \/ (alif|wāw)|small (wāw|yāʾ) \/ .*)$/u.test(s.kind)) {
      const hz = fullHamzah(shaper, cps, letter, letter[s.base]);
      if (hz) {
        const [, , bx1] = shaper.inkBounds(b.g);
        const hx = hz.g === b.g ? b.x + hz.cx : b.x + bx1 - (shaper.inkBounds(hz.g)[2] - hz.cx), hy = b.y + hz.cy;
        const d = Math.hypot((x0 + x1) / 2 - hx, (y0 + y1) / 2 - hy);
        if (d > HAMZAH_PLACE.near) out.push({ kind: s.kind, fault: `${text}: ${Math.round(d)} units from the hamzah's place` });
      }
    }
    if (s.side === "above" && inkMeets(shaper, b, x0, x1, y0 + 1, 1e6)) out.push({ kind: s.kind, fault: `${text}: not above its letter` });
    if (s.side === "below" && (inkMeets(shaper, b, x0, x1, -1e6, y1 - 1) || (s.kind.includes("yāʾ") && y1 > b.y + 1)))
      out.push({ kind: s.kind, fault: `${text}: not below its letter` });
    // (a small alif or round zero the font sets among its own letter's marks, a yāʾ's shaddah and fatḥah: the font's
    // stacking, not measured)
    const own = s.kind.startsWith("small alif / yāʾ") || s.kind.startsWith("round zero");
    for (const q of ps) {
      if (q === o || q === b || (own && q.letter === letter[s.sign])) continue;
      if (inkMeets(shaper, q, x0 - clear, x1 + clear, y0 - clear, y1 + clear)) { out.push({ kind: s.kind, fault: `${text}: within ${clear} of glyph ${q.g}` }); break; }
    }
  }
  return out;
}
