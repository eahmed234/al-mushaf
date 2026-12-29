/** What leaves the app is standard Unicode (src/standard.ts): every code point the engine maps for the font is mapped or
 *  left with a reason, no letter changes, and the published words come out clean. The words are the built data's. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { LEFT_ALONE, STANDARD, standardText } from "../src/standard.ts";
import { reportBody, shareText, type Report } from "../src/share.ts";
import { dataPath, slotsOf, waysPath, type DataIndex, type TextFile } from "../src/readings.ts";
import { REPO } from "../scripts/node.ts";

const hex = (c: string) => "U+" + c.codePointAt(0)!.toString(16).toUpperCase().padStart(4, "0");

/** The pairs of `FONT_MAP` as the engine's source writes them. */
function fontMap(): [string, string][] {
  const source = readFileSync(join(REPO, "engine/src/layout.rs"), "utf8");
  const [, n, body] = /const FONT_MAP: \[\(char, char\); (\d+)\] = \[([^\]]*)\];/.exec(source)!;
  const cp = (h: string) => String.fromCodePoint(parseInt(h, 16));
  const pairs = [...body.matchAll(/\('\\u\{([0-9a-f]+)\}', '\\u\{([0-9a-f]+)\}'\)/g)].map((m): [string, string] => [cp(m[1]), cp(m[2])]);
  assert.equal(pairs.length, +n, "every pair of FONT_MAP is read");
  return pairs;
}

/** What is wrong with the table for a font map: a code point not decided, or sent as another mark than the font's (the
 *  font's U+034F draws nothing: here nothing is sent). */
function undecided(map: readonly [string, string][]): string[] {
  return map.flatMap(([from, to]) => {
    if (from in LEFT_ALONE) return from in STANDARD ? [`${hex(from)}: both mapped and left alone`] : [];
    if (!(from in STANDARD)) return [`${hex(from)}: neither mapped nor left alone`];
    return STANDARD[from] === (to === "\u034f" ? "" : to) ? [] : [`${hex(from)}: not the mark the font draws`];
  });
}

test("every code point of the engine's font map is decided: mapped to the font's mark, or left with a reason", () => {
  const map = fontMap();
  assert.deepEqual(undecided(map), []);
  assert.deepEqual(Object.keys(STANDARD).sort(), map.map(([from]) => from).sort(), "nothing else is mapped");
  assert.ok(Object.values(LEFT_ALONE).every((why) => why.length > 0));
  // broken input: an entry added to the font map, and one that draws another mark
  assert.deepEqual(undecided([...map, ["\u06e0", "\u06df"]]), ["U+06E0: neither mapped nor left alone"]);
  assert.deepEqual(undecided([["\u0657", "\u08f1"]]), ["U+0657: not the mark the font draws"]);
});

/** Every word of the two sūrahs as any rāwī has it, with his choices' forms, in every published text file. */
function words(surahs: readonly number[]): string[] {
  const out = new Set<string>();
  for (const tree of [dataPath(), waysPath()]) {
    const read = <T>(file: string): T => JSON.parse(readFileSync(join(REPO, "web/public", tree, file), "utf8")) as T;
    for (const part of read<DataIndex>("index.json").parts) {
      const f = read<TextFile>(part.text.file);
      const here = slotsOf(f).flatMap((s, i) => (surahs.includes(+s.split(":")[0]) ? [i] : []));
      for (const r of Object.values(f.ruwat)) {
        for (const i of here) {
          const w = f.words[r.w[i]];
          if (!w) continue;
          for (const item of [w[0], ...(w[1] ? Object.values(w[1][1]) : [])]) {
            for (const t of [item.text, item.hafs]) if (typeof t === "string") out.add(t);
          }
        }
      }
    }
  }
  return [...out];
}
// Hūd for the imālah's dot (11:41), al-Sajdah for the line of a sajdah (32:15); both have the open tanwīn and the round zero
const WORDS = words([11, 32]);

/** The mapped code points a text still has. */
const left = (text: string) => [...new Set(Array.from(text))].filter((c) => c in STANDARD && !(c in LEFT_ALONE)).map(hex);
/** A text's letters: without its marks. */
const letters = (text: string) => text.replace(/\p{M}/gu, "");

test("the published words of two sūrahs: none keeps a mapped code point, no letter changes, and once is enough", () => {
  const raw = WORDS.join(" ");
  assert.deepEqual(left(raw).sort(), Object.keys(STANDARD).map(hex).sort(), "broken input: the words as published have every one");
  for (const w of WORDS) {
    const sent = standardText(w);
    assert.equal(letters(sent), letters(w), w);
    assert.equal(standardText(sent), sent, w);
  }
  assert.deepEqual(left(standardText(raw)), []);
});

test("no code point of the Arabic blocks becomes a letter, and mapping twice is mapping once", () => {
  for (let c = 0x600; c <= 0x8ff; c++) {
    const s = String.fromCodePoint(c), sent = standardText(s);
    assert.equal(letters(sent), letters(s), hex(s));
    assert.equal(standardText(sent), sent, hex(s));
  }
});

test("a shared āyah and a report send the mapped words", () => {
  const picked = Object.keys(STANDARD).map((c) => WORDS.find((w) => w.includes(c))!);
  const shared = shareText({ words: picked, sign: null, place: "P", rawi: "R", link: "L" });
  assert.equal(shared, `${picked.map(standardText).join(" ")}\nP · R\nL`);
  assert.deepEqual(left(shared), []);
  const r: Report = { rawi: "R", page: "page 1", place: "1:1", word: picked[0], choices: [`farsh 1:1:1: ${picked[2]}`], stop: null, shown: "x", version: "v" };
  assert.deepEqual(left(r.word + r.choices[0]).length, 2, "broken input: the report's words as published");
  assert.deepEqual(left(reportBody(r)), []);
});
