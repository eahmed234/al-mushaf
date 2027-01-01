/** The bar of the first opening (src/opening.ts): it only goes forward, and is full when every part is in. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { OPENING_PARTS, openingBar } from "../src/opening.ts";
import { readerSource } from "./reader_sources.ts";

/** The shares a bar says for the parts coming in one after another. */
const said = (make: typeof openingBar, parts: readonly string[], comes: (string | undefined)[]) => {
  const shares: number[] = [];
  const bar = make(parts, (s) => shares.push(s));
  comes.forEach((p) => bar(p));
  return shares;
};
const forward = (s: number[]) => s.every((x, i) => i === 0 || x >= s[i - 1]);

test("the bar starts empty, only goes forward, and is full with every part in", () => {
  const comes = [undefined, "code", "site", "site", "nothing", "font", "layout", "page"];
  const shares = said(openingBar, OPENING_PARTS, comes);
  assert.equal(shares[0], 0);
  assert.equal(shares[shares.length - 1], 1);
  assert.ok(forward(shares), `${shares}`);
  // broken: a share of the parts asked so far runs back when another is asked
  const asked: typeof openingBar = (_, show) => { let n = 0, done = 0; return (p) => { n += p === "site" ? 2 : 1; done++; show(done / n); }; };
  assert.ok(!forward(said(asked, OPENING_PARTS, comes)));
});

test("each part is said where it comes in, and the bar shows nothing without a script", () => {
  const src = readerSource();
  for (const part of OPENING_PARTS) assert.match(src, new RegExp(`(openingIn|inNow)\\("${part}"\\)`), part);
  const html = readFileSync(new URL("../index.html", import.meta.url), "utf8"), hidden = /<span class="bar" hidden aria-hidden="true">/;
  assert.match(html, hidden);
  assert.doesNotMatch(html.replace('class="bar" hidden', 'class="bar"'), hidden, "broken input: a bar standing with no script to fill it");
});
