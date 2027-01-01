/** The two screen layouts (src/screen.ts): every screen gets one of them and not both, and the page's CSS asks the same. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { defaultWidth, PHONE, WIDE } from "../src/screen.ts";

type Screen = [w: number, h: number, pointer: "coarse" | "fine" | "none"];
/** The few features used here, as a browser reads them. */
const matches = (query: string, [w, h, pointer]: Screen) => query.split(",").some((q) => [...q.matchAll(/\(([a-z-]+): ([^)]+)\)/g)].every(([, k, v]) => {
  const n = parseFloat(v);
  return k === "max-width" ? w <= n : k === "min-width" ? w >= n : k === "max-height" ? h <= n : k === "min-height" ? h >= n : k === "pointer" ? pointer === v : assert.fail(k);
}));
const SCREENS: [Screen, boolean][] = [
  [[390, 844, "coarse"], true], [[844, 390, "coarse"], true], [[932, 430, "coarse"], true], [[667, 375, "coarse"], true], [[600, 900, "fine"], true],
  [[768, 1024, "coarse"], false], [[1024, 768, "coarse"], false], [[1024, 380, "coarse"], false], [[844, 390, "fine"], false], [[900, 400, "none"], false], [[1440, 900, "fine"], false],
];

test("a phone upright or on its side, and nothing else, is a phone", () => {
  for (const [s, phone] of SCREENS) {
    assert.equal(matches(PHONE, s), phone, `phone ${s}`);
    assert.equal(matches(WIDE, s), !phone, `wide ${s}`);
  }
  // broken input: the width alone takes a phone on its side for a wide screen
  assert.ok(!matches("(max-width: 719.98px)", [844, 390, "coarse"]));
});

test("the app's style asks the same", () => {
  const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
  const asked = [...css.matchAll(/@media ([^{]*\b(?:719\.98|720)px[^{]*)\{/g)].map((m) => m[1].trim());
  assert.ok(asked.length >= 1, String(asked.length));
  for (const q of asked) assert.ok(q === PHONE || q === WIDE, q);
  // broken input: a query by the width alone
  assert.ok(!([PHONE, WIDE] as string[]).includes("(max-width: 719.98px)"));
});

test("beside the column a page is shown whole; a small screen without one opens it wider", () => {
  const paged = { scrolls: false, column: false, phone: false };
  assert.equal(defaultWidth(440, 900, 700, { ...paged, column: true }), 440);
  assert.equal(defaultWidth(440, 800, 700, paged), 680);
  assert.equal(defaultWidth(370, 390, 780, { ...paged, phone: true }), 370, "an upright phone keeps the whole page");
  assert.equal(defaultWidth(200, 844, 330, { ...paged, phone: true }), 680, "on its side it does not");
  assert.equal(defaultWidth(440, 900, 700, { ...paged, column: true, scrolls: true }), 680, "a scrolled text is not a page");
  assert.equal(defaultWidth(650, 900, 700, paged), 650);
  // broken input: the column not asked, the page opens past the screen's height
  assert.notEqual(defaultWidth(440, 900, 700, paged), 440);
});
