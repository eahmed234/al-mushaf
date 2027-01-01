/** The app's colours and faces (src/tokens.css): index.html names no colour of its own and none of the old variables, every
 *  variable it asks for is one there is, and each face is in the build with its licence. index.html's first script and its
 *  theme-color say their colours before any style is read; test/theme.test.ts holds those to theme.ts. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { shellOf } from "../src/sw.ts";
import { licences } from "../vite.config.ts";

const read = (f: string) => readFileSync(new URL(`../${f}`, import.meta.url), "utf8");
const html = read("index.html"), tokens = read("src/tokens.css");

/** index.html's style: the <style> blocks and every style="…", comments out. */
const styles = (page: string) => [...page.matchAll(/<style>([\s\S]*?)<\/style>|\sstyle="([^"]*)"/g)].map((m) => m[1] ?? `{${m[2]}}`)
  .join("\n").replace(/\/\*[\s\S]*?\*\//g, "");
/** The values that name a colour (a declaration block's values only: `#add` in a selector is an id). */
const COLOUR = /#[0-9a-f]{3,8}(?![\w-])|(?<![\w-])(?:(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(|(?:white|black|red|green|blue|gold|gr[ae]y|silver|cream|ivory|beige|maroon|navy|teal|olive|orange|yellow|brown|purple|pink|crimson|tan)(?![\w-]))/i;
const colours = (page: string) => [...styles(page).matchAll(/\{([^{}]*)\}/g)].flatMap((b) => b[1].split(";"))
  .filter((d) => COLOUR.test(d.slice(d.indexOf(":") + 1))).map((d) => d.trim());

const OLD = /--(?:ground|paper|green|green-dark|gold|gold-text|outline|hair|grabber|sel|muted|refuse|refuse-bg|refuse-line|flash|tint|sheet-shadow|bar-shadow|bar-bg|pop-shadow|page-shadow|note-shadow|scrim|field|placeholder|head-line|on-green|tag-ink|bg|surface|line-strong|text|text-2|accent)(?![\w-])/g;
const old = (text: string) => [...new Set(text.match(OLD) ?? [])];

/** The variables `page` asks for that neither tokens.css, the page itself nor the reader's code gives it. */
const code = readdirSync(new URL("../src/", import.meta.url), { recursive: true, encoding: "utf8" }).filter((f) => f.endsWith(".ts")).map((f) => read(`src/${f}`)).join("\n");
const given = new Set([...`${tokens}\n${html}`.matchAll(/(--[\w-]+)\s*:/g), ...code.matchAll(/setProperty\("(--[\w-]+)"/g)].map((m) => m[1]));
const unknown = (page: string) => [...new Set([...page.matchAll(/var\((--[\w-]+)/g)].map((m) => m[1]))].filter((v) => !given.has(v));

test("index.html takes its colours from tokens.css: none of its own, and no old variable", () => {
  assert.match(html, /<link rel="stylesheet" href="\/src\/tokens\.css">/);
  assert.ok(styles(html).length > 10_000, "the style was read");
  assert.deepEqual(colours(html), []);
  assert.deepEqual(old(html), []);
  assert.deepEqual(old(code), [], "nor does the reader's code ask for one");
  assert.deepEqual(unknown(html), []);
  const bad = html.replace("</style>", "#add .x { color: var(--green); border-color: #1F5B45 }\n.y { box-shadow: 0 0 4px rgba(0, 0, 0, .5) }\n.z { fill: white }\n.w { gap: var(--nowhere) }\n</style>");
  assert.deepEqual(colours(bad), ["border-color: #1F5B45", "box-shadow: 0 0 4px rgba(0, 0, 0, .5)", "fill: white"], "broken input: colours of its own");
  assert.deepEqual(colours('<p style="color:#8A2F1B">'), ["color:#8A2F1B"]);
  assert.deepEqual(old(bad), ["--green"], "broken input: an old name");
  assert.deepEqual(unknown(bad), ["--green", "--nowhere"], "broken input: a variable nothing gives");
});

/** What is wrong with the faces: one in src/fonts/ that tokens.css does not load or that has no OFL 1.1 to go with it, or one
 *  loaded that is not there. */
function faces(files: string[], css: string, licence: (name: string) => string | null): string[] {
  const asked = [...css.matchAll(/url\("\.\/fonts\/([^"]+)"\)/g)].map((m) => m[1]);
  return [
    ...asked.filter((f) => !files.includes(f)).map((f) => `${f}: not in src/fonts/`),
    ...files.filter((f) => !asked.includes(f)).map((f) => `${f}: not in tokens.css`),
    ...files.filter((f) => !licence(f.replace(/\.woff2$/, ""))?.includes("SIL OPEN FONT LICENSE Version 1.1")).map((f) => `${f}: no licence`),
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
  assert.deepEqual(notNaskh(read("index.html")), []);
  assert.deepEqual(notNaskh(read("index.html").replace(".slist .sa { font-family: var(--poem);", ".slist .sa {")), [".slist .sa"], "broken input");
});

test("each face is loaded from src/fonts/, swaps in, and its licence is published beside it", () => {
  assert.deepEqual(fonts, ["amiri.woff2", "commissioner.woff2", "marhey.woff2"]);
  assert.deepEqual(faces(fonts, tokens, licenceOf), []);
  assert.equal(tokens.match(/font-display: swap/g)!.length, fonts.length);
  assert.deepEqual(faces([...fonts, "new.woff2"], tokens, licenceOf), ["new.woff2: not in tokens.css", "new.woff2: no licence"], "broken input");
  assert.deepEqual(faces(fonts.slice(1), tokens, licenceOf), ["amiri.woff2: not in src/fonts/"], "broken input");
  const out: Record<string, string> = {};
  (licences().generateBundle as any).call({ emitFile: (f: { fileName: string; source: Buffer }) => { out[f.fileName] = String(f.source); } });
  assert.deepEqual(Object.keys(out).filter((f) => !f.includes("/")), fonts.map((f) => `${f}.LICENSE.txt`));
  for (const f of fonts) assert.equal(out[`${f}.LICENSE.txt`], licenceOf(f.replace(/\.woff2$/, "")));
  // Vite names them in assets/, which the worker's shell holds whole (src/sw.ts `shellOf`)
  const built = fonts.map((f) => `assets/${f.replace(".woff2", "-0a1b2c3d.woff2")}`);
  assert.deepEqual(shellOf(["index.html", ...built], null), ["/", "/read/", "/about/", "/ar/", "/ar/about/", "/privacy/", "/ar/privacy/", ...built.map((f) => `/${f}`)]);
});
