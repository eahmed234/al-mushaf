/**
 * One way from a page of the pack to the view drawn (src/dress.ts). The reader, the scripts that draw pages and the checks of
 * whole pages come through it: what puts a page together is named by no other file, but the module that defines it and the
 * tests that try that function on its own. Read off the sources as text, as keyboard.test.ts and i18n.test.ts read theirs.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { dress, layoutOptions, withMadd } from "../src/dress.ts";
import { indopakView } from "../src/indopak.ts";
import { LINE_PITCH, textWidthOf } from "../src/justify.ts";
import { layoutPage } from "../src/layout.ts";
import { readerGeometry } from "../src/setting.ts";
import { loadIndopak, loadView } from "../scripts/node.ts";
import { PAGES } from "../scripts/page_layouts.ts";
import { besideOf, indopakOn } from "./dressed.ts";
import type { ViewCtx } from "./fits.ts";
import { maddSide } from "./madd_built.ts";
import { checkView } from "./view_checks.ts";

const WEB = join(import.meta.dirname, "..");

/** What makes a page of the pack into the page drawn, and the module that has each. */
const DRESSING: Readonly<Record<string, string>> = {
  indopakView: "indopak", composed: "stops", stopsOf: "stopset", maddView: "madd", maddShown: "madd_reader",
  withSajdahs: "sajdahs", withoutHizb: "juzquarters",
  signsShown: "pausesigns", withPauseSigns: "pausesigns", withPrintSigns: "pausesigns", signsBefore: "pausesigns", printBefore: "pausesigns",
};
/** The tests of those functions one by one, and which each tries. */
const ONE_BY_ONE: Readonly<Record<string, readonly string[]>> = {
  "test/dress.test.ts": ["indopakView"],
  "test/indopak.test.ts": ["indopakView"],
  "test/juzquarters.test.ts": ["withoutHizb"],
  "test/madd.test.ts": ["maddView"],
  "test/madd_data.test.ts": ["maddView"],
  "test/pause_signs.test.ts": ["indopakView", "signsShown", "withPauseSigns", "withPrintSigns", "signsBefore", "printBefore"],
  "test/sajdahs.test.ts": ["withSajdahs"],
  "test/sajdah_checks.ts": ["withSajdahs"],
  "test/stopset.test.ts": ["indopakView", "stopsOf", "composed", "withPauseSigns", "signsBefore"],
  "test/stops.test.ts": ["composed"],
};

/** A source without its comments. */
const code = (text: string) => text.replace(/\/\*[\s\S]*?\*\/|(^|[^:\\"'`])\/\/.*$/gm, "$1");
/** The names of `DRESSING` a file has to do with: imported by name, or through a module taken whole. */
export function handled(text: string): string[] {
  const own = code(text), out = new Set<string>();
  // (each at the head of its line, or behind no quote: an import written in a string, as below, is none)
  for (const m of own.matchAll(/^[ \t]*(?:import|export)\s+(?!type\b)\{([^}]*)\}\s*from\s*"([^"]+)"/gm))
    for (const part of m[1].split(",")) {
      const name = part.trim().split(/\s+as\s+/)[0];
      if (Object.hasOwn(DRESSING, name) && m[2].endsWith(`/${DRESSING[name]}.ts`)) out.add(name);
    }
  for (const m of own.matchAll(/^(?:[ \t]*import\s+\*\s+as\s+\w+\s+from\s*|[^"'`\n]*\bimport\(\s*)"([^"]+)"/gm))
    for (const [name, module] of Object.entries(DRESSING)) if (m[1].endsWith(`/${module}.ts`)) out.add(name);
  return [...out].sort();
}
/** What is wrong with the files (`path` under web/ → text): each that handles what it may not, and each leave not used. */
export function byHand(files: ReadonlyMap<string, string>): string[] {
  const out: string[] = [];
  for (const [f, text] of files) {
    if (f === "src/dress.ts") continue;
    const got = handled(text), may = ONE_BY_ONE[f] ?? [];
    // (a module may take from another what its own work is made of: madd_reader.ts is `maddView` with the layout's options)
    const own = f === "src/madd_reader.ts" ? ["maddView"] : [];
    for (const name of got) if (!may.includes(name) && !own.includes(name)) out.push(`${f}: ${name}, which src/dress.ts is to do for it`);
    for (const name of may) if (!got.includes(name)) out.push(`${f}: no ${name} here any more: take it out of ONE_BY_ONE`);
  }
  return out;
}

const sources = (): Map<string, string> => new Map(["src", "src/reader", "scripts", "test", "test/units"].flatMap((dir) =>
  readdirSync(join(WEB, dir)).filter((f) => f.endsWith(".ts")).map((f): [string, string] => [`${dir}/${f}`, readFileSync(join(WEB, dir, f), "utf8")])));

test("a page is put together by src/dress.ts: the reader, the scripts and the checks of whole pages do not do it by hand", () => {
  const files = sources();
  assert.deepEqual(byHand(files), []);
  // broken inputs: a unit that writes its pages IndoPak itself, the reader counting its own sajdahs, a script taking the
  // module whole, a test asking for it where it is run
  for (const [f, line] of [
    ["test/units/lines_indopak.ts", `import { indopakView } from "../../src/indopak.ts";`],
    ["src/reader.ts", `import { withSajdahs, wordWithSajdah } from "./sajdahs.ts";`],
    ["scripts/landing.ts", `import * as pause from "../src/pausesigns.ts";`],
    ["test/mono.test.ts", `const { maddShown } = await import("../src/madd_reader.ts");`],
  ]) assert.notDeepEqual(byHand(new Map([...files, [f, `${line}\n${files.get(f)}`]])), [], line);
});

/** The files that take the reader's drawing from the landing page's script, which has pictures only: it is scripts/drawn.ts's. */
const fromLanding = (files: ReadonlyMap<string, string>): string[] => [...files].filter(([, text]) =>
  [...code(text).matchAll(/^[ \t]*import\s*\{([^}]*)\}\s*from\s*"[^"]*\/landing\.ts"/gm)].some((m) => /(^|[\s,])(drawn|packOf|catalogueOf|site)\b/.test(m[1]))).map(([f]) => f);

test("the page as the reader draws it is had from scripts/drawn.ts, not from the landing page's script", () => {
  const files = sources();
  assert.deepEqual(fromLanding(files), []);
  // broken input: a script that takes it from the landing page's
  const line = `import { drawn, inkBox } from "./landing.ts";`;
  assert.deepEqual(fromLanding(new Map([...files, ["scripts/decisions_words.ts", `${line}\n${files.get("scripts/decisions_words.ts")}`]])), ["scripts/decisions_words.ts"]);
});

test("dress writes a page's first and last word by the words beside it, which the view alone does not say", () => {
  const texts = (v: ReturnType<typeof loadView>) => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).flatMap((i) => (i.t === "word" ? [i.text ?? i.hafs] : []));
  // (the 13-line page 13 ends inside 2:67: its last word is read on)
  const v = JSON.parse(readFileSync(join(WEB, "../build/indopak13/page/indopak13/hafs_p013.json"), "utf8")) as ReturnType<typeof loadView>;
  const pack = besideOf(v, "indopak13"), d = indopakOn("indopak13");
  assert.deepEqual(texts(dress({ pack, view: v }, d)), texts(indopakView(v, pack)));
  // broken input: the same page with nothing said of the words beside it
  assert.notDeepEqual(texts(dress({ pack: {}, view: v }, d)), texts(dress({ pack, view: v }, d)));
});

test("a page drawn with its madd signs is checked with them: no rule bar where the sign says the length", async () => {
  // (Warsh's 13-line page 13 has madd places that differ from Ḥafṣ's)
  const shaper = await loadIndopak(), d = indopakOn("indopak13");
  const v = JSON.parse(readFileSync(join(WEB, "../build/indopak13/page/indopak13/warsh_p013.json"), "utf8")) as ReturnType<typeof loadView>;
  const madd = withMadd(v, maddSide("warsh", 13, "indopak13")), drawn = dress({ pack: besideOf(v, "indopak13"), madd }, d);
  const ctx: ViewCtx = {
    shaper, geom: { ...readerGeometry(shaper.upem, textWidthOf("indopak13"), LINE_PITCH), rows: PAGES.indopak13.rows },
    fontSha: shaper.config.sha256!, options: layoutOptions(madd, d),
  };
  checkView(ctx, drawn);
  // broken input: a drawing that keeps the bars of the kinds it has signs for
  assert.throws(() => checkView({ ...ctx, layout: (s, x, o) => layoutPage(s, x, { ...o, noBars: undefined }) }, drawn), /rule bars/);
});
