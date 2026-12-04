/** Abū Jaʿfar's sakt sign on the openings (thaw of 2026-12-04): the font anchors the small sīn (U+06DC) over a final
 *  alif or a sukūn but not over a maddah or a bare letter, where HarfBuzz leaves it on the baseline. `pieces` sets
 *  each sīn over its own letter, clear of its neighbours' signs, with room made between the letters (`SAKT`), as the
 *  Abū Jaʿfar print draws them (build/print_sheets/sakt_openings.png, tools/sakt_sheet.py). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { pieces, saktFault, SAKT, type Piece } from "../src/layout.ts";
import { loadShaper } from "../scripts/node.ts";

const shaper = await loadShaper();
const SIN = shaper.glyphOf(0x06dc)!;
const top = (g: number) => shaper.inkBounds(g)[3];
const bottom = (g: number) => shaper.inkBounds(g)[1];
const PAUSE = /[ۖ-ۛ]/u;

// every distinct opening shape as the engine writes it for Abū Jaʿfar, and two with the pause sign the page puts back
const OPENINGS = ["اۜلٓۜمٓۜ", "اۜلٓۜمٓۜصٓۜ", "اۜلٓۜرۜ", "اۜلٓۜرۜۚ", "اۜلٓۜمٓۜرۜ", "كٓۜهۜيۜعٓۜصٓۜ", "طۜهۜ", "طۜسٓۜمٓۜ", "طۜسٓۜ", "طۜسٓۜۚ",
  "يۜسٓۜ", "صٓۜۚ", "حۜمٓۜ", "عٓۜسٓۜقٓۜ", "قٓۜۚ", "نٓۜۚ"];

test("every sīn of every opening stands over its own letter, above its marks, clear of the other signs", () => {
  for (const text of OPENINGS) {
    const cps = Array.from(text);
    const { pieces: ps } = pieces(shaper, text);
    const sins = ps.filter((p) => p.g === SIN);
    assert.equal(sins.length, cps.filter((c) => c === "ۜ").length, text);
    assert.equal(saktFault(shaper, text, ps), null);
    for (const s of sins) {
      assert.equal(s.scale, SAKT.scale);
      const mine = ps.filter((p) => p.letter === s.letter && p.g !== SIN && !PAUSE.test(cps[p.ch]));
      const highest = Math.max(...mine.map((p) => p.y + top(p.g)));
      assert.ok(s.y + bottom(SIN) * s.scale >= highest + SAKT.gap - 0.5, `${text}: a sīn at ${s.y} under its letter's marks (${highest})`);
    }
  }
});

test("broken input: two signs drawn too close (or a sīn off its letter) are caught", () => {
  const text = "اۜلٓۜمٓۜ";
  const { pieces: ps } = pieces(shaper, text);
  const sins = ps.filter((p) => p.g === SIN);
  // the alif's sīn moved onto the lām's: overlapping
  const onto: Piece[] = ps.map((p) => (p === sins[sins.length - 1] ? { ...p, x: sins[sins.length - 2].x + 20, y: sins[sins.length - 2].y } : p));
  assert.match(saktFault(shaper, text, onto) ?? "", /within/);
  // the alif's sīn side by side with the lām's, at its height: off its letter
  const off: Piece[] = ps.map((p) => (p === sins[0] ? { ...p, x: p.x + 200 } : p));
  assert.match(saktFault(shaper, text, off) ?? "", /off its letter|within/);
  // the pause sign set back over the letter, at its sīn's height (stacked with the sign, as the font does)
  const q = pieces(shaper, "قٓۜۚ").pieces;
  const sin = q.find((p) => p.g === SIN)!;
  const back: Piece[] = q.map((p) => (p.ch === 3 ? { ...p, x: sin.x, y: sin.y + 150 } : p));
  assert.equal(saktFault(shaper, "قٓۜۚ", q), null);
  assert.match(saktFault(shaper, "قٓۜۚ", back) ?? "", /within/);
});

test("broken input: the raw shaping leaves the sīn of الٓمٓ on the baseline", () => {
  const raw = shaper.shapeWord("اۜلٓۜمٓۜ").glyphs.filter((g) => g.g === SIN);
  assert.ok(raw.length === 3 && raw.every((g) => g.dy === 0 && g.dx === 0));
});

test("joined letters get a tatweel, unjoined ones space: the word widens rather than a sign moving", () => {
  const plain = shaper.shapeWord("كٓهيعٓصٓ").advance;
  const { pieces: ps, advance } = pieces(shaper, "كٓۜهۜيۜعٓۜصٓۜ");
  assert.ok(advance > plain, `${advance} > ${plain}`);
  assert.ok(ps.some((p) => p.g === shaper.glyphOf(0x0640)), "a tatweel in a join");
});

test("a sīn the font anchors (عِوَجَاۜ, بَلۡۜ) is left where the font puts it", () => {
  for (const text of ["عِوَجَاۜ", "بَلۡۜ"]) {
    const raw = shaper.shapeWord(text).glyphs.find((g) => g.g === SIN)!;
    const p = pieces(shaper, text).pieces.find((q) => q.g === SIN)!;
    assert.equal(p.y, raw.dy, text);
    assert.equal(p.scale, 1, text);
  }
});
