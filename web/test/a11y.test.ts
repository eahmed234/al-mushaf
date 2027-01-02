/** F22: the page's text layer for a screen reader. Its words are the page view's own, in order, for every reading and
 *  page tried; it follows a changed option; the āyah numbers are the rāwī's own count; a sūrah that begins mid-page is
 *  named where it begins. The words come from the exported page views and the built packs; none is typed here. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { announcement, layerBoxes, layerWords, textLayer, textLayerHtml, unlikeHafs, type Box, type TextPart } from "../src/a11y.ts";
import { compareReadings } from "../src/compare.ts";
import { catalogueLabeller } from "../src/labels.ts";
import { readFileSync } from "node:fs";
import { resolve, Refused } from "../src/pack.ts";
import type { PageView } from "../src/layout.ts";
import { loadView, publishedCatalogue } from "../scripts/node.ts";
import { loadPack } from "./packs.ts";

/** The view's words by the plainest reading of it: every word item's text, else Ḥafṣ's, in line and item order. */
function viewWords(v: PageView): string[] {
  const out: string[] = [];
  for (const l of v.lines) if (l.type === "text") for (const it of l.items) if (it.t === "word") { const t = it.text ?? it.hafs; if (t) out.push(t); }
  return out;
}
const SAJDAH = /۩/g;
const noSajdah = (ws: string[]) => ws.map((w) => w.replace(SAJDAH, ""));
const ends = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).filter((it) => it.t === "ayah").map((it) => it.t === "ayah" ? [it.n, it.text] : []);

// a mid-page sūrah (Qālūn p106: al-Māʾidah from line 6; Ḥafṣ p221: Hūd), the first page of a sūrah (Warsh p50), a plain page
const PAGES: [string, number][] = [["warsh", 3], ["warsh", 50], ["hafs", 176], ["qalun", 106], ["susi", 221], ["khalaf_an_hamzah", 3], ["hafs", 604]];

test("the text layer's words are the view's words, in order, for several rāwī and pages", () => {
  for (const [r, p] of PAGES) {
    const v = loadView(r, p);
    const want = viewWords(v);
    assert.ok(want.length > 40, `${r} p${p}`);
    // (the sajdah sign is added to its word: a listener should hear the prostration)
    assert.deepEqual(noSajdah(layerWords(textLayer(v))), want, `${r} p${p}`);
  }
});

test("the sajdah sign is kept where the page has one, and nowhere else", () => {
  const v = loadView("hafs", 176);
  const n = v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).filter((it) => it.t === "word" && it.sajdah !== undefined).length;
  assert.ok(n > 0);
  assert.equal(layerWords(textLayer(v)).filter((w) => w.includes("۩")).length, n);
  assert.equal(layerWords(textLayer(loadView("warsh", 3))).filter((w) => w.includes("۩")).length, 0);
});

test("no stop sign is read as a word: the pause signs stay out of the layer's text", () => {
  const v = loadView("warsh", 50);
  const signs = v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).filter((it) => it.t === "word" && it.pause).length;
  assert.ok(signs > 5, "the page has pause signs");
  assert.ok(!/[ۖ-ۛ]/.test(layerWords(textLayer(v)).join("")));
});

test("the āyah ends are the page's, in the rāwī's own count; a part of an āyah on the page is its own element", () => {
  for (const [r, p] of PAGES) {
    const v = loadView(r, p);
    const parts = textLayer(v);
    const got = parts.flatMap((x) => (x.kind === "ayah" && x.end ? [[x.end.n, x.end.sign]] : []));
    assert.deepEqual(got, ends(v), `${r} p${p}`);
    // each element holds the words up to one end only: no end in the middle of a part
    for (const x of parts) if (x.kind === "ayah") assert.ok(x.words.length > 0 || x.end, `${r} p${p}`);
  }
  // Warsh's and Ḥafṣ's counts differ on p3 (his first āyah there is the fifth, Ḥafṣ's the sixth): the layer follows the rāwī
  const w = textLayer(loadView("warsh", 3)), h = textLayer(loadView("hafs", 3));
  const first = (ps: TextPart[]) => ps.flatMap((x) => (x.kind === "ayah" && x.end ? [x.end.n] : []))[0];
  assert.notEqual(first(w), first(h));
  // the last words of a page continue into the next page: a part with no end is allowed there, and only there
  const open = textLayer(loadView("hafs", 3)).filter((x) => x.kind === "ayah" && !x.end);
  assert.ok(open.length <= 1);
});

test("a sūrah that begins mid-page is named where it begins, with its basmalah, after the words of the sūrah before", () => {
  for (const [r, p, before, after] of [["qalun", 106, "4", "5"], ["susi", 221, "10", "11"]] as const) {
    const v = loadView(r, p);
    const parts = textLayer(v, () => "name");
    const i = parts.findIndex((x) => x.kind === "surah");
    assert.ok(i > 0, `${r} p${p}: the heading is not first`);
    assert.equal((parts[i] as Extract<TextPart, { kind: "surah" }>).surah, +after);
    assert.equal(parts[i + 1].kind, "basmalah");
    assert.equal(parts.filter((x) => x.kind === "surah").length, 1);
    // the words before the heading belong to the earlier sūrah, those after to the new one
    const sur = (x: TextPart) => (x.kind === "ayah" ? x.slots[0]?.split(":")[0] : undefined);
    for (const x of parts.slice(0, i)) assert.equal(sur(x), before, `${r} p${p}`);
    for (const x of parts.slice(i + 2)) assert.equal(sur(x), after, `${r} p${p}`);
    // the heading is the view's own name; the basmalah its own text
    const hdr = v.lines.find((l) => l.type === "surah_header")!;
    const html = textLayerHtml(parts);
    assert.ok(hdr.type === "surah_header" && (!hdr.name || html.includes(`<h3>`)), `${r} p${p}`);
    if (hdr.type === "surah_header" && hdr.name) assert.ok(html.includes(hdr.name), `${r} p${p}`);
  }
  // a page with no sūrah heading has none in the layer
  assert.equal(textLayer(loadView("hafs", 176)).filter((x) => x.kind === "surah").length, 0);
});

test("words left open before a heading stay before it (placeholders, no Qurʾānic text)", () => {
  const w = (slot: string, text: string) => ({ t: "word" as const, slot, text });
  const lines = [
    { n: 1, type: "text" as const, items: [w("1:1:1", "w1"), { t: "ayah" as const, n: 1, slot: "1:1:1", text: "e1" }, w("2:1:1", "w2")] },
    { n: 2, type: "surah_header" as const, surah: 3 },
    { n: 3, type: "basmalah" as const, surah: 3, text: "b" },
    { n: 4, type: "text" as const, items: [w("3:1:1", "w3")] },
  ];
  const parts = textLayer({ lines }, (n) => `s${n}`);
  assert.deepEqual(parts.map((x) => x.kind), ["ayah", "ayah", "surah", "basmalah", "ayah"]);
  assert.deepEqual(layerWords(parts), ["w1", "w2", "w3"]);
  assert.equal((parts[2] as { name: string }).name, "s3", "a header with no name takes the sūrah's");
});

test("the basmalah the print has in the header is read after the sūrah's name, as one on its own line is", () => {
  const text = "b", tail = { n: 3, type: "text" as const, items: [{ t: "word" as const, slot: "3:1:1", text: "w" }] };
  const own = [{ n: 1, type: "surah_header" as const, surah: 3, name: "s" }, { n: 2, type: "basmalah" as const, surah: 3, text }, tail];
  const shared = [{ n: 1, type: "surah_header" as const, surah: 3, name: "s", text }, tail];
  assert.deepEqual(textLayer({ lines: shared }), textLayer({ lines: own }));
  // broken input: a header that has lost it
  assert.notDeepEqual(textLayer({ lines: [{ ...shared[0], text: undefined } as typeof own[0], tail] }), textLayer({ lines: own }));
});

test("a changed option changes the text layer, and the new layer is the new view's words", () => {
  let changes = 0;
  for (const [r, p] of [["warsh", 3], ["qalun", 106]] as const) {
    const pack = loadPack(r, p);
    const base = resolve(pack, {});
    const baseWords = layerWords(textLayer(base));
    assert.deepEqual(noSajdah(baseWords), viewWords(base));
    for (const [name, wujuh] of pack.keys) for (const w of wujuh) {
      let v: PageView;
      try { v = resolve(pack, { [name]: w }); } catch (e) { if (e instanceof Refused) continue; throw e; }
      const words = layerWords(textLayer(v));
      assert.deepEqual(noSajdah(words), viewWords(v), `${r} p${p} ${name}=${w}`);
      if (JSON.stringify(viewWords(v)) !== JSON.stringify(viewWords(base))) {
        changes++;
        // a layer built from the page before the change (what a layer that ignored the option would show) is not the new one
        assert.notDeepEqual(noSajdah(baseWords), noSajdah(words), `${r} p${p} ${name}=${w}`);
      }
    }
  }
  assert.ok(changes >= 3, `${changes} option changes moved the words`);
});

test("the layer's HTML escapes what it is given and names a heading without a name by the word sūrah only", () => {
  const html = textLayerHtml([{ kind: "surah", surah: 1, name: "<b>x</b>" }, { kind: "basmalah", text: "a&b" },
    { kind: "ayah", words: ["<i>", "w"], slots: ["1:1:1", "1:1:2"], end: { n: 1, sign: "&" } }, { kind: "surah", surah: 2, name: "" }]);
  assert.ok(!html.includes("<b>") && !html.includes("<i>"), html);
  assert.ok(html.includes("&lt;b&gt;") && html.includes("a&amp;b") && html.includes("&lt;i&gt; w &amp;"), html);
  assert.equal((html.match(/<h3>/g) ?? []).length, 2);
  assert.equal((html.match(/<p>/g) ?? []).length, 2);
});

/** What a paragraph of the layer says of its own, outside the elements of its words and its end. */
const ownText = (html: string) => [...html.matchAll(/<p>(.*?)<\/p>/g)].filter((m) => m[1].includes("<span")).map((m) => m[1].replace(/<span[^>]*>.*?<\/span>/g, ""));

test("a paragraph of words has no text of its own: the spaces are in the words, and the āyah end is an element too", () => {
  const parts = textLayer(loadView("warsh", 3));
  const html = textLayerHtml(parts, { choices: new Set(), hint: "h" });
  const own = ownText(html);
  assert.ok(own.length > 5);
  assert.deepEqual(own.filter(Boolean), []);
  assert.equal([...html.matchAll(/<span data-end>/g)].length, parts.filter((p) => p.kind === "ayah" && p.end).length);
  // broken input: the words joined by spaces, as a reader by paragraph read them, "Space. Space."
  assert.notDeepEqual(ownText(html.replaceAll("</span><span", "</span> <span")).filter(Boolean), []);
});

test("the words read otherwise than by Ḥafṣ are the ones Compare shades against him, and each is described", () => {
  const v = loadView("warsh", 3), labelled = catalogueLabeller(publishedCatalogue("warsh")!);
  const unlike = unlikeHafs(v, labelled), shaded = [...compareReadings(v, loadView("hafs", 3)).keys()];
  assert.ok(shaded.length > 20);
  assert.deepEqual([...unlike.keys()].sort(), [...shaded].sort());
  assert.ok([...unlike.values()].filter((names) => names.length).length > 10, "rules by name");
  assert.equal(unlikeHafs(loadView("hafs", 3), catalogueLabeller(publishedCatalogue("hafs")!)).size, 0);
  // broken input: a view without its rules tells the differences of spelling alone
  assert.notDeepEqual([...unlikeHafs({ lines: v.lines, rules: [] }, labelled).keys()].sort(), [...shaded].sort());
  const parts = textLayer(v), noted = new Map([...unlike.keys()].map((s) => [s, "n"]));
  const described = (html: string) => [...html.matchAll(/data-word="([^"]+)" tabindex="-1" aria-describedby="n"/g)].map((m) => m[1]);
  assert.deepEqual(described(textLayerHtml(parts, { choices: new Set(), hint: "h", noted })).sort(), [...shaded].sort());
  assert.deepEqual(described(textLayerHtml(parts, { choices: new Set(), hint: "h" })), []);
});

test("each word's element lies over the word as it is drawn; an end beside its last word, a header over its line", () => {
  const word = (slot: string, x0: number, x1: number) => ({ slot, line: 1, x0, x1, y0: 10, y1: 30 });
  const line = (n: number, y: number) => ({ n, type: "text" as const, y, x0: 40, x1: 150, naturalWidth: 0, width: 0, glyphs: [0, 0] as [number, number] });
  const dl = { x0: -10, width: 200, height: 100, words: [word("1:1:1", 100, 150), word("1:1:2", 40, 90)], lines: [line(1, 24), line(2, 64)] } as unknown as Parameters<typeof layerBoxes>[1];
  const lines = [{ n: 2, type: "surah_header" as const, surah: 2, text: "b" }];
  const at = layerBoxes({ lines }, dl), whole = (b: Box | undefined) => b && [b.left, b.top, b.width, b.height].map(Math.round);
  assert.deepEqual(whole(at.word("1:1:1")), [55, 10, 25, 20]);
  assert.deepEqual(whole(at.end("1:1:2")), [20, 10, 5, 20]);
  assert.deepEqual([at.headings.map(whole), at.basmalahs.map(whole)], [[[25, 50, 55, 10]], [[25, 60, 55, 10]]]);
  assert.equal(at.word("9:9:9"), undefined);
  // broken input: the margin beside the page left out of account, and the words sit beside where they are drawn
  assert.notDeepEqual(whole(layerBoxes({ lines }, { ...dl, x0: 0 }).word("1:1:1")), whole(at.word("1:1:1")));
});

/** What of the sheet lets a word's element be found by touch and pressed, unseen. */
const layerCssFaults = (css: string) => [
  /\.surface > \.text-layer \{[^}]*position: absolute; top: 0; left: 0; right: 0;[^}]*color: transparent;[^}]*pointer-events: none;/,
  /\.surface > \.text-layer :is\(\[data-word\][^)]*\) \{ position: absolute;[^}]*pointer-events: auto; \}/,
  /\.ghost \.surface > \.text-layer \* \{ pointer-events: none; \}/,
  // no ring of its own round a word beside the frame drawn for it, and none anywhere after a finger's press
  /\.surface > svg ~ \.text-layer \[data-word\]:focus \{ outline: none; \}/,
  /:root\[data-touch\] :is\(#card, #card \.cw, \.text-layer \[data-word\][^)]*\):focus \{ outline: none; \}/,
].filter((re) => !re.test(css)).map(String);

test("the layer over the drawing is unseen, and its words alone take a press", () => {
  const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
  assert.deepEqual(layerCssFaults(css), []);
  for (const [from, to] of [["color: transparent; line-height: 1", "line-height: 1"], ["overflow: hidden; pointer-events: auto; }", "overflow: hidden; }"], [":root[data-touch] :is(#card, #card .cw, ", ":root[data-touch] :is("]]) {
    assert.ok(css.includes(from), from);
    assert.notDeepEqual(layerCssFaults(css.replace(from, to)), [], from);
  }
});

test("the announcement says who, the page and the sūrah; two readings are compared; nothing else", () => {
  assert.equal(announcement(["Warsh ʿan Nāfiʿ"], 3, ["Al-Baqarah"]), "Warsh ʿan Nāfiʿ, page 3, Al-Baqarah");
  assert.equal(announcement(["A", "B"], 106, ["X", "Y"]), "Comparing A with B, page 106, X and Y");
  assert.equal(announcement(["A"], 5, ["X", "Y", "Z"]), "A, page 5, X, Y and Z");
  assert.equal(announcement(["A"], 5, []), "A, page 5");
});
