/** The page colour (src/theme.ts): index.html's first script says what theme.ts says, and by day and by night every text
 *  colour (src/tokens.css) is readable on every ground it is set on. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { barsFor, dressBars, PAGE_MARKS, readColour, still, THEME_COLOR, themeOf } from "../src/theme.ts";
import { contrast, nightStyle, PAPER } from "../src/night.ts";
import { monoStyle, PAPER_MONO } from "../src/mono.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { readerSource } from "./reader_sources.ts";

const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");

const reader = readerSource();

test("a new reader is as the device; a stored state keeps its colour, and with none the white page", () => {
  assert.deepEqual([null, undefined, 5, "night", []].map(readColour), ["auto", "auto", "auto", "auto", "auto"]);
  assert.deepEqual([{}, { colour: "x" }, { colour: "paper" }, { colour: "night" }, { colour: "mono" }, { colour: "auto" }].map(readColour), ["paper", "paper", "paper", "night", "mono", "auto"]);
  assert.equal(themeOf("paper", true), "day");
  assert.equal(themeOf("night", false), "night");
  assert.equal(themeOf("auto", false), "day");
  assert.equal(themeOf("auto", true), "night");
  for (const dark of [false, true]) assert.equal(themeOf("mono", dark), "mono");
  assert.deepEqual((["auto", "paper", "night", "mono"] as const).map((c) => themeOf(c, false, true)), ["mono", "day", "night", "mono"], "a chosen colour stands on a screen with none");
  const writes = (src: string) => /setItem\(READER, .*, colour \}\)\);/.test(src);
  assert.ok(writes(reader), "the colour is always written, or a new reader's state reads as an old one");
  assert.ok(!writes(reader.replace(", colour }));", ", ...(colour !== \"auto\" ? { colour } : {}) }));")), "broken input: auto left out");
});

test("the first script of the page sets the theme as theme.ts would", () => {
  const code = /<script>\n([\s\S]*?)<\/script>/.exec(html)![1];
  const styled = [html.indexOf('<link rel="stylesheet"'), html.indexOf("<style>")];
  assert.ok(styled.every((at) => html.indexOf("<script>") < at), "before anything is painted");
  const first = (stored: string | null, dark: boolean, script: string, monochrome = false) => {
    const attrs: Record<string, string> = {}, meta = { content: THEME_COLOR.day };
    const doc = { documentElement: { setAttribute: (k: string, v: string) => { attrs[k] = v; } }, querySelector: () => ({ setAttribute: (_: string, v: string) => { meta.content = v; } }) };
    const device = (q: string) => ({ matches: q === "(monochrome)" ? monochrome : dark });
    new Function("localStorage", "matchMedia", "document", script)({ getItem: () => stored }, device, doc);
    return [attrs["data-theme"] ?? "day", meta.content];
  };
  /** As the reader reads `resumed`. */
  const parsed = (kept: string | null): unknown => { try { return JSON.parse(kept ?? "null"); } catch { return null; } };
  const stored = [null, "{bad", "null", "5", "\"night\"", "[]", "{}", ...["paper", "night", "mono", "auto", "x"].map((colour) => JSON.stringify({ colour }))];
  const differs = (script: string) => stored.flatMap((kept) => [false, true].flatMap((dark) => {
    const want = themeOf(readColour(parsed(kept)), dark), got = first(kept, dark, script);
    return got[0] === want && got[1] === THEME_COLOR[want] ? [] : [`${kept} ${dark}`];
  }));
  assert.deepEqual(differs(code), []);
  assert.deepEqual(differs(code.replace(": \"auto\";", ": \"paper\";")), ["null true", "{bad true", "null true", "5 true", "\"night\" true", "[] true"], "broken input: a white flash for a new reader on a dark phone");
  assert.deepEqual(differs(code.replace('c === "auto" && matchMedia("(prefers', 'c !== "paper" && matchMedia("(prefers')), ["{} true", "{\"colour\":\"x\"} true"], "broken input: night for a reader from before");
  // a screen with no colour: black and white for "as the device" alone
  const grey = (script: string) => stored.flatMap((kept) => [false, true].flatMap((dark) => {
    const colour = readColour(parsed(kept)), want = themeOf(colour, dark, true), got = first(kept, dark, script, true);
    return got[0] === want && got[1] === THEME_COLOR[want] && (want === "mono") === (colour === "auto" || colour === "mono") ? [] : [`${kept} ${dark}`];
  }));
  assert.deepEqual(grey(code), []);
  assert.ok(grey(code.replace('matchMedia("(monochrome)").matches', "false")).includes("null false"), "broken input: the screen's lack of colour unheeded");
});

test("in the app the phone's bars have light icons over the night page, and only where the page is behind them", () => {
  const android = (v: number) => `Mozilla/5.0 (Linux; Android 16; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/${v}.0.0.0 Mobile Safari/537.36`;
  const iphone = "Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148";
  assert.deepEqual([iphone, android(140), android(139)].map((ua) => barsFor("night", ua)), ["DARK", "DARK", "LIGHT"], "a web view before 140 keeps a white strip there");
  for (const theme of ["day", "mono"] as const) for (const ua of [iphone, android(150)]) assert.equal(barsFor(theme, ua), "LIGHT", theme);
  const asked: string[] = [], shell = { Plugins: { SystemBars: { setStyle: async (o: { style: string }) => { asked.push(o.style); } } } };
  for (const theme of ["day", "night", "day"] as const) dressBars(theme, shell, iphone);
  assert.deepEqual(asked, ["LIGHT", "DARK", "LIGHT"]);
  assert.doesNotThrow(() => dressBars("night", undefined, iphone), "a browser has no such bars");
});

const tokens = readFileSync(new URL("../src/tokens.css", import.meta.url), "utf8");
const block = (selector: string) => {
  const body = tokens.slice(tokens.indexOf(`${selector} {`)).split("}")[0];
  return Object.fromEntries([...body.matchAll(/--([\w-]+):\s*(#[0-9A-Fa-f]{6})/g)].map((m) => [m[1], m[2]]));
};
const day = block(":root"), night = { ...day, ...block(":root[data-theme=night]") }, mono = { ...day, ...block(":root[data-theme=mono]") };

/** [text, the grounds it is set on] (src/app.css's rules). */
const PAIRS: [string, string[]][] = [
  ["ink", ["page", "table", "blush"]],
  ["mute", ["page", "table", "blush"]],
  ["on", ["ink"]],
  ["on-madder", ["madder", "opening"]],
];
const faint = (v: Record<string, string>) => PAIRS.flatMap(([text, grounds]) =>
  grounds.map((g) => [text, g, contrast(v[text], v[g])] as const).filter(([, , c]) => !(c >= 4.5)).map(([t, g, c]) => `${t} on ${g}: ${c.toFixed(2)}`));
/** `--dim` is only for what cannot be read or had, which WCAG 2.2, 1.4.3 holds to no ratio; it is there to be read all the
 *  same: 4.5:1 on the page, where the choices are, and 3:1 behind it. */
const lost = (v: Record<string, string>) => ([["page", 4.5], ["table", 3]] as const).filter(([g, least]) => !(contrast(v.dim, v[g]) >= least)).map(([g]) => g);

const coloured = (v: Record<string, string>) => Object.entries(v).filter(([, c]) => new Set([1, 3, 5].map((i) => c.slice(i, i + 2).toLowerCase())).size > 1).map(([k]) => k);
test("in black and white no variable of the screen has a hue: a grey screen shows it as it is", () => {
  assert.deepEqual(coloured(mono), []);
  assert.ok(coloured({ ...mono, madder: day.madder }).includes("madder"), "broken input: a day colour left");
  for (const c of Object.values(PAGE_MARKS.mono)) assert.deepEqual(coloured({ c }), []);
  assert.equal(mono.page.toLowerCase(), PAPER_MONO);
  assert.equal(mono.page.toUpperCase(), THEME_COLOR.mono);
  assert.equal(mono.ink.toLowerCase(), monoStyle(SLICE_STYLE).ink);
  assert.ok(contrast(monoStyle(SLICE_STYLE).ink, PAGE_MARKS.mono.changed) >= 7);
});

test("every text on its ground is 4.5:1 or more, by day, by night and in black and white", () => {
  for (const v of [day, night, mono]) assert.deepEqual([faint(v), lost(v)], [[], []]);
  assert.ok(faint({ ...night, mute: day.mute }).length > 0, "broken input: a day colour left at night");
  assert.deepEqual(faint({ ...night, "on-madder": night.on }), ["on-madder on madder: 2.71", "on-madder on opening: 1.71"], "broken input: the text on ink, on madder and on the opening at night");
  assert.deepEqual(lost({ ...night, dim: night.line }), ["page", "table"]);
  assert.deepEqual(lost({ ...night, dim: "#807b74" }), ["page"], "broken input: 4.31 on the page");
  assert.equal(night.page.toLowerCase(), PAPER.night);
  assert.equal(day.page.toLowerCase(), PAPER.day);
  assert.equal(night.page.toUpperCase(), THEME_COLOR.night);
  assert.equal(day.page.toUpperCase(), THEME_COLOR.day);
  assert.equal(night.ink.toLowerCase(), nightStyle(SLICE_STYLE).ink);
});

/** What of the page's own drawing is not the screen's: the marks behind and under the words, and the sūrah header's lines. */
const astray = (marks: typeof PAGE_MARKS, header: typeof SLICE_STYLE.header) => [
  ...(["day", "night", "mono"] as const).flatMap((k) => {
    const v = { day, night, mono }[k], want = { changed: v.blush, chosen: v.blush, line: v.madder, sign: v.ink };
    return Object.entries(want).filter(([part, c]) => marks[k][part as keyof typeof want] !== c.toLowerCase()).map(([part]) => `${k} ${part}`);
  }),
  ...[["ground", header.ground, PAPER.day], ["panel", header.panel, PAPER.day], ["rule", header.rule, SLICE_STYLE.ink]].filter(([, a, b]) => a !== b).map(([part]) => `header ${part}`),
];
test("the page's marks are the screen's colours, and its sūrah header is ink lines on the white page", () => {
  assert.deepEqual(astray(PAGE_MARKS, SLICE_STYLE.header), []);
  assert.deepEqual(astray({ ...PAGE_MARKS, night: { ...PAGE_MARKS.night, line: day.madder } }, { ...SLICE_STYLE.header, rule: "#b08d3c", ground: "#f3ead3" }),
    ["night line", "header ground", "header rule"], "broken input: the day's frame at night, and the gold header on cream");
});

test("the page's words stay readable on the boxes behind them at night", () => {
  const s = nightStyle(SLICE_STYLE);
  const colours = [s.ink, ...s.colours.flatMap(([, c]) => (typeof c === "string" ? [c] : Object.values(c))), s.farsh, s.fallback];
  const low = (fill: string) => colours.filter((c) => contrast(c, fill) < 4.5);
  assert.deepEqual(low(PAGE_MARKS.night.changed), []);
  assert.ok(low("#6b5a20").length > 0, "broken input: a box too light");
});

test("nothing moves where the device asks for less motion, nor in black and white", () => {
  const wrong = (f: (lessMotion: boolean, theme: string) => boolean) => ([[false, "day", false], [false, "night", false], [false, "mono", true], [true, "day", true], [true, "night", true]] as const)
    .filter(([lessMotion, theme, want]) => f(lessMotion, theme) !== want).map(([lessMotion, theme]) => `${lessMotion} ${theme}`);
  assert.deepEqual(wrong(still), []);
  assert.deepEqual(wrong((lessMotion) => lessMotion), ["false mono"], "broken input: the device alone heeded");
  // as the reader calls it: the device's setting and the page's attribute
  const g = globalThis as { document?: unknown; matchMedia?: unknown }, had = { document: g.document, matchMedia: g.matchMedia };
  try {
    g.matchMedia = () => ({ matches: false });
    assert.deepEqual([{ theme: "mono" }, {}].map((dataset) => { g.document = { documentElement: { dataset } }; return still(); }), [true, false]);
  } finally { Object.assign(g, had); }
});

test("the reader's script asks about motion in one place", () => {
  const src = new URL("../src/", import.meta.url);
  const files = ["", "reader/"].flatMap((d) => readdirSync(new URL(d, src)).filter((f) => f.endsWith(".ts")).map((f) => d + f));
  const askers = (more: Record<string, string> = {}) => files.filter((f) => /prefers-reduced-motion/.test(more[f] ?? readFileSync(new URL(f, src), "utf8")));
  assert.deepEqual(askers(), ["theme.ts"]);
  assert.deepEqual(askers({ "sheetdrag.ts": 'matchMedia("(prefers-reduced-motion: reduce)").matches' }), ["sheetdrag.ts", "theme.ts"], "broken input: asked past black and white");
});

/** What app.css stills under the device's setting and does not still the same way in black and white. */
function moving(css: string): string[] {
  const plain = css.replace(/\/\*[\s\S]*?\*\//g, ""), media = /@media[^{]*\{((?:[^{}]*\{[^{}]*\})*)\s*\}/g;
  const rules = (text: string) => [...text.matchAll(/([^{}]+)\{([^{}]*)\}/g)].flatMap((m) => m[1].split(/,(?![^(]*\))/).map((s) => `${s.trim()} { ${m[2].trim()} }`));
  const asked = [...plain.matchAll(media)].filter((m) => m[0].startsWith("@media (prefers-reduced-motion: reduce)"));
  // (a query written another way would be passed over)
  assert.equal(asked.length, plain.split("prefers-reduced-motion").length - 1);
  assert.ok(asked.length > 0);
  const always = new Set(rules(plain.replace(media, "")));
  return asked.flatMap((m) => rules(m[1])).filter((r) => !always.has(`:root[data-theme=mono] ${r}`));
}
test("every animation and fade app.css stills for less motion is stilled in black and white too", () => {
  const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
  assert.deepEqual(moving(css), []);
  assert.deepEqual(moving(css.replace(":root[data-theme=mono] #opening .bar i { transition: none; }", "")), ["#opening .bar i { transition: none; }"], "broken input: one rule said once");
  assert.deepEqual(moving(css.replace(".page.turn, .page.in-left,", ".page.turn, .page.new, .page.in-left,")), [".page.new { animation: none; }"], "broken input: a rule added under the query alone");
});

test("in black and white nothing fades at all, whatever sets a transition", () => {
  const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
  const fading = (sheet: string) => {
    const plain = sheet.replace(/\/\*[\s\S]*?\*\//g, "").replace(/@media[^{]*\{((?:[^{}]*\{[^{}]*\})*)\s*\}/g, "");
    const off = [...plain.matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter((m) => /(^|;)\s*transition:\s*none\s*!important/.test(m[2])).flatMap((m) => m[1].split(",").map((x) => x.trim()));
    return ["", " *", " *::before", " *::after"].filter((of) => !off.includes(`:root[data-theme=mono]${of}`));
  };
  assert.deepEqual(fading(css), []);
  assert.deepEqual(fading(css.replace(/^:root\[data-theme=mono\], .*transition: none !important; \}$/m, "")), ["", " *", " *::before", " *::after"], "broken input: the rule taken out");
  assert.deepEqual(fading(css.replace(":root[data-theme=mono] *::before, ", "")), [" *::before"], "broken input: a drawn part left out");
});
