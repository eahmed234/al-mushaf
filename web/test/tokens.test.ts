/** The app's colours and faces (src/tokens.css): the app's style (src/app.css, and what index.html writes itself) names no colour of
 *  its own and none of the old variables, every variable it asks for is one there is, and each face is in the build with its licence. index.html's first script and its
 *  theme-color say their colours before any style is read; test/theme.test.ts holds those to theme.ts. DESIGN.md at the root
 *  says the tokens again, and is held to them here. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { shellOf } from "../src/sw.ts";
import { licences } from "../vite.config.ts";

const read = (f: string) => readFileSync(new URL(`../${f}`, import.meta.url), "utf8");
const html = read("index.html"), css = read("src/app.css"), tokens = read("src/tokens.css");

/** The style of a page: its linked sheet (`sheet`), its <style> blocks and every style="…", comments out. */
const styles = (page: string, sheet = "") => [sheet, ...[...page.matchAll(/<style>([\s\S]*?)<\/style>|\sstyle="([^"]*)"/g)].map((m) => m[1] ?? `{${m[2]}}`)]
  .join("\n").replace(/\/\*[\s\S]*?\*\//g, "");
/** The values that name a colour (a declaration block's values only: `#add` in a selector is an id). */
const COLOUR = /#[0-9a-f]{3,8}(?![\w-])|(?<![\w-])(?:(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(|(?:white|black|red|green|blue|gold|gr[ae]y|silver|cream|ivory|beige|maroon|navy|teal|olive|orange|yellow|brown|purple|pink|crimson|tan)(?![\w-]))/i;
const colours = (page: string, sheet?: string) => [...styles(page, sheet).matchAll(/\{([^{}]*)\}/g)].flatMap((b) => b[1].split(";"))
  .filter((d) => COLOUR.test(d.slice(d.indexOf(":") + 1))).map((d) => d.trim());

const OLD = /--(?:ground|paper|green|green-dark|gold|gold-text|outline|hair|grabber|sel|muted|refuse|refuse-bg|refuse-line|flash|tint|sheet-shadow|bar-shadow|bar-bg|pop-shadow|page-shadow|note-shadow|scrim|field|placeholder|head-line|on-green|tag-ink|bg|surface|line-strong|text|text-2|accent)(?![\w-])/g;
const old = (text: string) => [...new Set(text.match(OLD) ?? [])];

/** The variables `page` asks for that neither tokens.css, the app's style nor the reader's code gives it. */
const code = readdirSync(new URL("../src/", import.meta.url), { recursive: true, encoding: "utf8" }).filter((f) => f.endsWith(".ts")).map((f) => read(`src/${f}`)).join("\n");
const given = new Set([...`${tokens}\n${css}\n${html}`.matchAll(/(--[\w-]+)\s*:/g), ...code.matchAll(/setProperty\("(--[\w-]+)"/g)].map((m) => m[1]));
const unknown = (page: string) => [...new Set([...page.matchAll(/var\((--[\w-]+)/g)].map((m) => m[1]))].filter((v) => !given.has(v));

test("the app's style takes its colours from tokens.css: none of its own, and no old variable", () => {
  const linked = /<link rel="stylesheet" href="\/src\/tokens\.css">\s*<link rel="stylesheet" href="\/src\/app\.css">/;
  assert.match(html, linked);
  assert.doesNotMatch(html.replace('href="/src/app.css"', 'href="/src/other.css"'), linked, "broken input: the app's style not linked");
  assert.ok(styles("", css).length > 10_000, "the style was read");
  const all = `${css}\n${html}`;
  assert.deepEqual(colours(html, css), []);
  assert.deepEqual(old(all), []);
  assert.deepEqual(old(code), [], "nor does the reader's code ask for one");
  assert.deepEqual(unknown(all), []);
  const bad = `${css}#add .x { color: var(--green); border-color: #1F5B45 }\n.y { box-shadow: 0 0 4px rgba(0, 0, 0, .5) }\n.z { fill: white }\n.w { gap: var(--nowhere) }\n`;
  assert.deepEqual(colours(html, bad), ["border-color: #1F5B45", "box-shadow: 0 0 4px rgba(0, 0, 0, .5)", "fill: white"], "broken input: colours of its own");
  assert.deepEqual(colours('<p style="color:#8A2F1B">'), ["color:#8A2F1B"]);
  assert.deepEqual(colours("<style>p { color: #8A2F1B }</style>"), ["color: #8A2F1B"]);
  assert.deepEqual(old(bad), ["--green"], "broken input: an old name");
  assert.deepEqual(unknown(bad), ["--green", "--nowhere"], "broken input: a variable nothing gives");
});

/** The sizes under 15 px the app's style writes that the Arabic interface does not raise to 14.5 or more: one written as a
 *  number, or one by a name whose value there is smaller. (The stack traces and codes in the monospace face are no
 *  interface text.) */
function smallArabic(css: string): string[] {
  const plain = css.replace(/\/\*[\s\S]*?\*\//g, ""), ar = /:root\[lang=ar\] \{([^}]*)\}/.exec(plain)?.[1] ?? "";
  const raised = (name: string) => Number(new RegExp(`${name}: ([\\d.]+)px`).exec(ar)?.[1] ?? 0);
  return [
    ...[...plain.matchAll(/font-size: ([\d.]+)px/g)].filter((m) => Number(m[1]) < 14.5).map((m) => m[0]),
    ...[...new Set([...plain.matchAll(/font-size: var\((--f\d+)\)/g)].map((m) => m[1]))].filter((v) => raised(v) < 14.5),
  ];
}
test("in the Arabic interface no text of the interface is under 14.5 px", () => {
  assert.deepEqual(smallArabic(css), []);
  assert.deepEqual(smallArabic(`${css}\n.x { font-size: 12.5px; }`), ["font-size: 12.5px"], "broken input: a size the Arabic cannot raise");
  assert.deepEqual(smallArabic(css.replace("--f125: 14.5px;", "--f125: 13px;")), ["--f125"], "broken input: raised too little");
});

/** The face of a font file, whose licence is its bold's too. */
const face = (file: string) => file.replace(/(-bold)?\.woff2$/, "");

/** What is wrong with the faces: one in src/fonts/ that tokens.css does not load or that has no OFL 1.1 to go with it, or one
 *  loaded that is not there. */
function faces(files: string[], css: string, licence: (name: string) => string | null): string[] {
  const asked = [...css.matchAll(/url\("\.\/fonts\/([^"]+)"\)/g)].map((m) => m[1]);
  return [
    ...asked.filter((f) => !files.includes(f)).map((f) => `${f}: not in src/fonts/`),
    ...files.filter((f) => !asked.includes(f)).map((f) => `${f}: not in tokens.css`),
    ...files.filter((f) => !licence(face(f))?.includes("SIL OPEN FONT LICENSE Version 1.1")).map((f) => `${f}: no licence`),
  ];
}
const fonts = readdirSync(new URL("../src/fonts/", import.meta.url)).sort();
const licenceOf = (name: string) => (existsSync(new URL(`../licenses/${name}-OFL.txt`, import.meta.url)) ? read(`licenses/${name}-OFL.txt`) : null);

/** Where the page's Arabic is not in the naskh: the sūrahs' names in the lists, and the running head and the number of a page. */
const NASKH = [".slist .sa", ".rhead", ".folio", ".pmark", "#flowhead > [lang=ar]"];
const notNaskh = (css: string) => {
  // a rule's selector begins after a brace (tried from every character, the page's body costs its length squared)
  const rules = [...css.matchAll(/(?<![^{}])([^{}]+)\{([^{}]*)\}/g)];
  return NASKH.filter((s) => !rules.some((m) => m[1].split(",").some((x) => x.trim() === s) && /font-family: var\(--poem\)/.test(m[2])));
};
test("the sūrahs' names and the page's head are in the naskh, not in the readers' face", () => {
  assert.deepEqual(notNaskh(css), []);
  assert.deepEqual(notNaskh(css.replace(".slist .sa { font-family: var(--poem);", ".slist .sa {")), [".slist .sa"], "broken input");
});

test("each face is loaded from src/fonts/, swaps in, and its licence is published beside it", () => {
  assert.deepEqual(fonts, ["amiri.woff2", "commissioner.woff2", "marhey.woff2", "noto-sans-arabic-bold.woff2", "noto-sans-arabic.woff2"]);
  assert.deepEqual(faces(fonts, tokens, licenceOf), []);
  assert.equal(tokens.match(/font-display: swap/g)!.length, fonts.length);
  assert.deepEqual(faces([...fonts, "new.woff2"], tokens, licenceOf), ["new.woff2: not in tokens.css", "new.woff2: no licence"], "broken input");
  assert.deepEqual(faces(fonts.slice(1), tokens, licenceOf), ["amiri.woff2: not in src/fonts/"], "broken input");
  const out: Record<string, string> = {};
  (licences().generateBundle as any).call({ emitFile: (f: { fileName: string; source: Buffer }) => { out[f.fileName] = String(f.source); } });
  assert.deepEqual(Object.keys(out).filter((f) => !f.includes("/")), fonts.map((f) => `${f}.LICENSE.txt`));
  for (const f of fonts) assert.equal(out[`${f}.LICENSE.txt`], licenceOf(face(f)));
  assert.match(out["noto-sans-arabic-bold.woff2.LICENSE.txt"], /^Copyright 2022 The Noto Project Authors \(https:\/\/github\.com\/notofonts\/arabic\)\n/);
  // Vite names them in assets/, which the worker's shell holds whole (src/sw.ts `shellOf`)
  const built = fonts.map((f) => `assets/${f.replace(".woff2", "-0a1b2c3d.woff2")}`).sort();
  assert.deepEqual(shellOf(["index.html", ...built], null), ["/", "/read/", "/about/", "/ar/", "/ar/about/", "/privacy/", "/ar/privacy/", ...built.map((f) => `/${f}`)]);
});

/** What is wrong with the interface's Arabic: a face of its own, named next after the Latin's, in two weights, each for the
 *  Arabic block alone, so that a page without Arabic fetches neither; and the one Arabic word of an English page of the site,
 *  the other language's name, left to the device so that none is fetched for it. */
function arabicFaceFaults(tokens: string, landing: string): string[] {
  const faces = [...tokens.matchAll(/@font-face \{ font-family: "Noto Sans Arabic";([^}]*)\}/g)].map((m) => m[1]);
  return [
    ...(faces.map((f) => /font-weight: (\d+);/.exec(f)?.[1]).join() === "400,700" ? [] : ["not its two weights"]),
    ...faces.filter((f) => !/unicode-range: U\+0600-06FF;/.test(f)).map(() => "fetched for a page with no Arabic"),
    ...(/--ui: Commissioner, "Noto Sans Arabic", var\(--ui-device\);/.test(tokens) ? [] : ["not next after Commissioner in --ui"]),
    ...(/\nnav \.o\[data-lang=ar\]\{font-family:Commissioner,var\(--ui-device\)\}/.test(landing) ? [] : ["fetched for the language's name on an English page"]),
  ];
}
test("the interface's Arabic has one face, fetched only where there is Arabic to set", () => {
  const landing = read("src/landing.css");
  assert.deepEqual(arabicFaceFaults(tokens, landing), []);
  assert.deepEqual(arabicFaceFaults(tokens.replace(" unicode-range: U+0600-06FF;", ""), landing), ["fetched for a page with no Arabic"], "broken input");
  assert.deepEqual(arabicFaceFaults(tokens.replace('Commissioner, "Noto Sans Arabic", var', "Commissioner, var"), landing), ["not next after Commissioner in --ui"], "broken input");
  assert.deepEqual(arabicFaceFaults(tokens, landing.replace("[data-lang=ar]{font-family", "[data-lang=xx]{font-family")), ["fetched for the language's name on an English page"], "broken input");
});

/** What DESIGN.md's frontmatter says that the stylesheets do not: its `colors` are the day values of tokens.css, token for
 *  token, and each corner and face it names is one the stylesheets write. The frontmatter's lines are `name: "value"`,
 *  read here without a YAML parser. */
function designFaults(design: string, tokens: string, sheets: string): string[] {
  const front = /^---\n([\s\S]*?)\n---\n/.exec(design)?.[1] ?? "";
  const group = (name: string) => new RegExp(`^${name}:\\n((?: .*\\n?)*)`, "m").exec(front)?.[1] ?? "";
  const pairs = (block: string) => [...block.matchAll(/^ {2}([\w-]+): "([^"]*)"$/gm)].map((m) => [m[1], m[2]] as const);
  const day = /:root \{([\s\S]*?)\n\}/.exec(tokens.replace(/\/\*[\s\S]*?\*\//g, ""))?.[1] ?? "";
  const vars = new Map([...day.matchAll(/(--[\w-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]));
  const full = (v: string): string => v.replace(/var\((--[\w-]+)\)/g, (_, n) => full(vars.get(n) ?? ""));
  const colour = new Map([...vars].filter(([, v]) => /^(#|rgba?\()/.test(v)).map(([n, v]) => [n.slice(2), v]));
  const named = new Map(pairs(group("colors")));
  const corners = new Set([...sheets.matchAll(/border-radius: ?([^;}]+)/g)].map((m) => m[1].trim()));
  const stacks = new Set(["--ui", "--ar", "--poem"].map((n) => full(vars.get(n) ?? "")));
  const faces = [...group("typography").matchAll(/^ {4}fontFamily: '([^']*)'$/gm)].map((m) => m[1]);
  return [
    ...[...colour].filter(([n, v]) => named.get(n) !== v).map(([n]) => `colors.${n}: not the stylesheet's`),
    ...[...named.keys()].filter((n) => !colour.has(n)).map((n) => `colors.${n}: no such token`),
    ...pairs(group("rounded")).filter(([, v]) => !corners.has(v)).map(([n]) => `rounded.${n}: no such corner`),
    ...(faces.length ? faces.filter((f) => !stacks.has(f)).map((f) => `no such face: ${f.split(",")[0]}`) : ["no faces read"]),
  ];
}
test("DESIGN.md's colours, corners and faces are the stylesheets'", () => {
  const design = read("../DESIGN.md"), sheets = `${css}\n${read("src/landing.css")}`;
  assert.deepEqual(designFaults(design, tokens, sheets), []);
  assert.deepEqual(designFaults(design.replace('  ink: "#141211"', '  ink: "#141212"'), tokens, sheets), ["colors.ink: not the stylesheet's"], "broken input: a changed hex");
  assert.deepEqual(designFaults(design.replace(/^  blush: .*\n/m, ""), tokens, sheets), ["colors.blush: not the stylesheet's"], "broken input: a token left out");
  assert.deepEqual(designFaults(design.replace('  ink:', '  gold: "#000000"\n  ink:'), tokens, sheets), ["colors.gold: no such token"], "broken input: a token of its own");
  assert.deepEqual(designFaults(design.replace('corner: "12px"', 'corner: "13px"'), tokens, sheets), ["rounded.corner: no such corner"], "broken input");
  assert.deepEqual(designFaults(design.replace("'Marhey, ", "'Lateef, "), tokens, sheets), ["no such face: Lateef"], "broken input");
});
