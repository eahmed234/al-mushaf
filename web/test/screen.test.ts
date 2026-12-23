/** The two screen layouts (src/screen.ts): every screen gets one of them and not both, and the page's CSS asks the same. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { PHONE, WIDE } from "../src/screen.ts";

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

test("index.html asks the same", () => {
  const css = readFileSync(new URL("../index.html", import.meta.url), "utf8");
  const asked = [...css.matchAll(/@media ([^{]*\b(?:719\.98|720)px[^{]*)\{/g)].map((m) => m[1].trim());
  assert.ok(asked.length >= 4, String(asked.length));
  for (const q of asked) assert.ok(q === PHONE || q === WIDE, q);
});
