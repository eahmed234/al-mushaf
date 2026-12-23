/** The page colour (src/theme.ts): index.html's first script says what theme.ts says, and by day and by night every text
 *  colour is readable on every ground it is set on. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { PAGE_MARKS, readColour, THEME_COLOR, themeOf } from "../src/theme.ts";
import { contrast, nightStyle, PAPER } from "../src/night.ts";
import { SLICE_STYLE } from "../src/style.ts";

const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");

test("paper unless night is chosen, or the device's night is asked for", () => {
  assert.deepEqual(["night", "auto", "paper", "dark", undefined, 1].map(readColour), ["night", "auto", "paper", "paper", "paper", "paper"]);
  assert.equal(themeOf("paper", true), "day");
  assert.equal(themeOf("night", false), "night");
  assert.equal(themeOf("auto", false), "day");
  assert.equal(themeOf("auto", true), "night");
});

test("the first script of the page sets the theme as theme.ts would", () => {
  const code = /<script>\n([\s\S]*?)<\/script>/.exec(html)![1];
  assert.ok(html.indexOf("<script>") < html.indexOf("<style>"), "before anything is painted");
  const first = (stored: string | null, dark: boolean) => {
    const attrs: Record<string, string> = {}, meta = { content: THEME_COLOR.day };
    const doc = { documentElement: { setAttribute: (k: string, v: string) => { attrs[k] = v; } }, querySelector: () => ({ setAttribute: (_: string, v: string) => { meta.content = v; } }) };
    new Function("localStorage", "matchMedia", "document", code)({ getItem: () => stored }, () => ({ matches: dark }), doc);
    return [attrs["data-theme"] ?? "day", meta.content];
  };
  for (const colour of ["paper", "night", "auto", "x"]) for (const dark of [false, true]) {
    const want = themeOf(readColour(colour), dark);
    assert.deepEqual(first(JSON.stringify({ colour }), dark), [want, THEME_COLOR[want]], `${colour} ${dark}`);
  }
  assert.deepEqual(first(null, true), ["day", THEME_COLOR.day], "nothing stored");
  assert.deepEqual(first("{bad", true), ["day", THEME_COLOR.day]);
});

const block = (selector: string) => {
  const body = html.slice(html.indexOf(`${selector} {`)).split("}")[0];
  return Object.fromEntries([...body.matchAll(/--([\w-]+):\s*(#[0-9A-Fa-f]{6})/g)].map((m) => [m[1], m[2]]));
};
const day = block(":root"), night = { ...day, ...block(":root[data-theme=night]") };

/** [text, the grounds it is set on] (index.html's rules). */
const PAIRS: [string, string[]][] = [
  ["ink", ["ground", "paper", "sel", "hair", "field", "refuse-bg", "flash"]],
  ["muted", ["ground", "paper", "sel", "hair", "flash", "refuse-bg"]],
  ["green", ["ground", "paper", "sel", "hair"]],
  ["green-dark", ["sel"]],
  ["gold-text", ["ground", "paper"]],
  ["refuse", ["paper", "refuse-bg"]],
  ["tag-ink", ["tint"]],
  ["placeholder", ["field"]],
  ["paper", ["green", "green-dark"]],
  ["on-green", ["green"]],
];
const faint = (v: Record<string, string>) => PAIRS.flatMap(([text, grounds]) =>
  grounds.map((g) => [text, g, contrast(v[text], v[g])] as const).filter(([, , c]) => !(c >= 4.5)).map(([t, g, c]) => `${t} on ${g}: ${c.toFixed(2)}`));

test("every text on its ground is 4.5:1 or more, by day and by night", () => {
  assert.deepEqual(faint(day), []);
  assert.deepEqual(faint(night), []);
  assert.ok(faint({ ...night, muted: day.muted }).length > 0, "broken input: a day colour left at night");
  assert.equal(night.paper.toLowerCase(), PAPER.night);
  assert.equal(night.ground, THEME_COLOR.night);
  assert.equal(day.ground, THEME_COLOR.day);
  assert.equal(night.ink.toLowerCase(), nightStyle(SLICE_STYLE).ink);
});

test("the page's words stay readable on the boxes behind them at night", () => {
  const s = nightStyle(SLICE_STYLE);
  const colours = [s.ink, ...s.colours.flatMap(([, c]) => (typeof c === "string" ? [c] : Object.values(c))), s.farsh, s.fallback];
  const low = (fill: string) => colours.filter((c) => contrast(c, fill) < 4.5);
  assert.deepEqual(low(PAGE_MARKS.night.changed), []);
  assert.ok(low("#6b5a20").length > 0, "broken input: a box too light");
});
