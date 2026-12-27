/** The night page (src/night.ts): every colour readable on the dark ground, its hue kept, two rules apart by day apart by
 *  night. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { contrast, hexOf, nightStyle, oklch, PAPER } from "../src/night.ts";
import { SLICE_STYLE, type Style } from "../src/style.ts";

const marks = (s: Style): string[] => [...s.colours.flatMap(([, c]) => (typeof c === "string" ? [c] : Object.values(c))), s.farsh, s.fallback, s.wajhFallback];
const night = nightStyle(SLICE_STYLE);

test("contrast and OKLCH: known values, and there and back", () => {
  assert.ok(Math.abs(contrast("#000000", "#ffffff") - 21) < 1e-6);
  assert.ok(Math.abs(contrast("#777777", "#ffffff") - 4.48) < 0.01);
  for (const c of [...marks(SLICE_STYLE), "#ffffff", "#000000"]) assert.equal(hexOf(oklch(c)), c);
});

test("at night the ink and every mark stand out from the ground", () => {
  const faint = (s: Style) => [s.ink, ...marks(s)].filter((c) => contrast(c, PAPER.night) < 7);
  assert.deepEqual(faint(night), []);
  assert.ok(contrast(night.missing, PAPER.night) > 3.5);
  assert.ok(contrast(night.ink, night.header.panel) > 7 && contrast(night.header.rule, night.header.ground) > 3);
  assert.ok(faint(SLICE_STYLE).length > 5);   // broken input: the day's colours on the night's ground
});

test("a mark keeps its hue, and two colours apart by day are apart by night", () => {
  const day = marks(SLICE_STYLE), dark = marks(night);
  const apart = (a: string, b: string) => { const [x, y] = [a, b].map(oklch).map(([L, C, h]) => [L, C * Math.cos(h), C * Math.sin(h)]); return Math.hypot(...x.map((v, i) => v - y[i])); };
  day.forEach((c, i) => {
    const [, C, h] = oklch(c), [, , n] = oklch(dark[i]);
    if (C > 0.03) assert.ok(Math.abs(Math.atan2(Math.sin(n - h), Math.cos(n - h))) < 0.12, `${c} → ${dark[i]}`);
    day.forEach((d, j) => { if (c !== d && apart(c, d) > 0.08) assert.ok(apart(dark[i], dark[j]) > 0.02, `${c} ${d} → ${dark[i]} ${dark[j]}`); });
  });
  // everything that is not a colour is the day's
  assert.deepEqual({ ...night.bar }, { ...SLICE_STYLE.bar });
  assert.equal(night.header.height, SLICE_STYLE.header.height);
});

test("the grounds are the page's own (tokens.css)", () => {
  const css = readFileSync(new URL("../src/tokens.css", import.meta.url), "utf8").toLowerCase();
  for (const g of [PAPER.day, PAPER.night]) assert.ok(css.includes(`--page: ${g}`), g);
});
