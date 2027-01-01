/** The two screen layouts (src/screen.ts): every screen gets one of them and not both, and the page's CSS asks the same. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { defaultWidth, fittedWidth, PHONE, WIDE } from "../src/screen.ts";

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

test("beside the column and on an upright screen a page is shown whole; a low one with no column opens it wider", () => {
  const paged = { scrolls: false, column: false };
  assert.equal(defaultWidth(440, 900, 700, { ...paged, column: true }), 440);
  assert.equal(defaultWidth(440, 800, 700, paged), 680);
  assert.equal(defaultWidth(370, 390, 780, paged), 370, "an upright phone keeps the whole page");
  assert.equal(defaultWidth(200, 844, 330, paged), 680, "on its side it does not");
  assert.equal(defaultWidth(558, 768, 965, paged), 558, "a tablet upright keeps it too");
  assert.equal(defaultWidth(440, 900, 700, { column: true, scrolls: true }), 680, "a scrolled text is not a page");
  assert.equal(defaultWidth(650, 900, 700, paged), 650);
  // broken input: the column not asked, the page opens past the screen's height
  assert.notEqual(defaultWidth(440, 900, 700, paged), 440);
});

test("at every window from 320x480 to 1920x1200 the whole page fits, and an upright one opens on it", () => {
  // as the reader draws it: the Madinah page's box (taller on a phone), the area's padding and the page's border on a phone
  // and elsewhere, the running head and folio (reader.ts `headRoom`), the foot line under the page
  const PW = 1040, FOOT = 59;
  const drawn = (phone: boolean) => (phone ? { PH: 1992, padW: 8, padH: 7, frame: 0 } : { PH: 1666, padW: 40, padH: 24, frame: 2 });
  const head = (w: number, frame: number) => 2 * Math.min(22, Math.max(13, w * 0.026)) * 1.7 + frame;
  /** The windows where the page as `opens` opens it does not lie whole between the head and the foot line. */
  const cut = (opens: (w0: number, W: number, H: number) => number) => {
    const out: string[] = [];
    for (let w = 320; w <= 1920; w += 8) for (let h = 480; h <= 1200; h += 8) {
      const { PH, padW, padH, frame } = drawn(w < 720), W = w - padW, H = h - FOOT - padH;
      const tall = (at: number) => (at - frame) * PH / PW + head(at, frame);
      const w0 = fittedWidth(PW, PH, W, H, frame, (at) => head(at ?? W, frame));
      if (tall(w0) > H + 1) out.push(`fit ${w}x${h}`);
      else if (W <= H && tall(opens(w0, W, H)) > H + 1) out.push(`open ${w}x${h}`);
    }
    return out;
  };
  assert.deepEqual(cut((w0, W, H) => defaultWidth(w0, W, H, { scrolls: false, column: W > 960 })), []);
  // broken input: a page under 560 px opened at 680 on an upright screen that is no phone, as at 768x1024
  const before = cut((w0, W, H) => (W >= 680 && w0 < 560 ? Math.max(w0, Math.min(W, 680)) : w0));
  assert.ok(before.includes("open 768x1024"), before.slice(0, 5).join(", "));
});
