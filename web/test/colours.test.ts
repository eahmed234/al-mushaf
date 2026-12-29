/** The marks' colours by day (src/style.ts): each readable on the white page, and no two alike. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { contrast, oklch, PAPER } from "../src/night.ts";
import { SLICE_STYLE, type Style } from "../src/style.ts";

const marks = (s: Style): [string, string][] => [
  ...s.colours.flatMap(([p, c]): [string, string][] => (typeof c === "string" ? [[p, c]] : Object.entries(c).map(([k, v]) => [`${p} ${k}`, v]))),
  ["farsh", s.farsh], ["fallback", s.fallback], ["wajhFallback", s.wajhFallback],
];
const recolour = (s: Style, from: string, to: string): Style => JSON.parse(JSON.stringify(s).replaceAll(from, to));

/** Large letters need 3:1 (WCAG 2.2, 1.4.3). */
const faint = (s: Style) => marks(s).filter(([, c]) => contrast(c, PAPER.day) < 3).map(([k]) => k);

/** Two different colours nearer than this (OKLab) are hard to tell apart in a letter. */
const NEAR = 0.045;
/** Bars, not letters, for the most part, with the word card to name them: two blues, and two greys. */
const KNOWN = new Set(["#08519c #1f4e9c", "#7f7f7f #8c8c8c"]);
const lab = (hex: string) => { const [L, C, h] = oklch(hex); return [L, C * Math.cos(h), C * Math.sin(h)]; };
function alike(s: Style): string[] {
  const all = [...new Set(marks(s).map(([, c]) => c))].sort();
  return all.flatMap((a, i) => all.slice(i + 1).filter((b) => Math.hypot(...lab(a).map((x, k) => x - lab(b)[k])) < NEAR).map((b) => `${a} ${b}`)).filter((p) => !KNOWN.has(p));
}

test("every mark is readable on the white page", () => {
  assert.deepEqual(faint(SLICE_STYLE), []);
  // broken input: idghām's yellow before 2026-12-23, 1.9:1 (the ghunnah before lām and rāʾ and Abū Jaʿfar's ikhfāʾ, `dabt`, have the
  // same colour: the nūn sākinah's)
  assert.deepEqual(faint(recolour(SLICE_STYLE, "#877d07", "#bcbd22")), ["idgham_", "ghunna_lam_ra", "dabt"]);
});

test("no two marks look alike", () => {
  assert.deepEqual(alike(SLICE_STYLE), []);
  // broken input: idghām darkened along its own hue only, into the imālah green
  assert.equal(alike(recolour(SLICE_STYLE, "#877d07", "#7a8a30")).length, 1);
});
