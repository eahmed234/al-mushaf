/**
 * The IndoPak text that src/indopak.ts is held to: DigitalKhatt's, of a 15-line Indo-Pak muṣḥaf of Ḥafṣ (tools/sources.tsv,
 * `digitalkhatt-indopak-text`), word by word against Ḥafṣ's words in the page views. test/indopak.test.ts compares the two.
 *
 * `node scripts/indopak_text.ts` writes build/indopak_letters.md: the words whose letters the Indo-Pak muṣḥaf writes in another
 * way than the rāwī's own rasm, which the app keeps.
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { respell } from "../src/indopak.ts";
import type { PageView } from "../src/layout.ts";
import { need, REPO, VIEW_HOW, VIEWS } from "./node.ts";

export const TEXT = join(REPO, "sources/digitalkhatt/digitalkhatt-js-d562f16/quran_text_indopak_15.ts");
const HOW = "fetch it with: python3 tools/fetch_sources.py (from the repo root)";

/** A word of the Indo-Pak text, and the signs that stand after it (its pause signs, the end of its āyah). */
export interface PrintWord { text: string; tail: string }

/** The lines of the file's `quranText = [[ '…', … ], …]`. */
export function linesOf(src: string): string[] {
  const at = src.indexOf("quranText = [");
  if (at < 0) throw new Error("no quranText in the file");
  const out: string[] = [];
  let depth = 0;
  for (const m of src.slice(at + "quranText = ".length).matchAll(/'((?:[^'\\]|\\.)*)'|[[\]]/gu)) {
    if (m[0] === "[") depth++;
    else if (m[0] === "]") { if (!--depth) return out; } else out.push(m[1]);
  }
  throw new Error("quranText does not end");
}

/** What a word is recognised by, whichever way it is written: its letters without hamzah and alif. */
const skeleton = (t: string) => t.replace(/[أإآٱ]/gu, "ا").replaceAll("ؤ", "و").replace(/[ئىی]/gu, "ي").replaceAll("ة", "ه")
  .replace(/[^\u0621-\u063a\u0641-\u064a]/gu, "").replace(/[ءا]/gu, "");
/** The same without wāw and yāʾ, which stand for a hamzah or an alif in one of the two and not in the other (14 words). */
const consonants = (t: string) => skeleton(t).replace(/[وي]/gu, "");
/** The one word written as two with a letter more (its nūn, merged into the lām, is written). */
const WITH_NUN = "72:16:1";
const LETTER = /[\u0621-\u064a]/u;

/** The Indo-Pak word of each of Ḥafṣ's words (slot → text, in order). Throws where a word is not the one the slot has. */
export function align(lines: readonly string[], words: ReadonlyMap<string, string>): Map<string, PrintWord> {
  const slots = [...words.keys()], basmalah = slots.slice(0, 4).map((s) => skeleton(words.get(s)!)).join("");
  // the words of the lines, but the sūrahs' names and their basmalahs (al-Fātiḥah's is the first āyah)
  const toks: string[] = [];
  let headers = 0, header = false;
  for (const l of lines) {
    if (l.startsWith("سُورَةُ ")) { headers++; header = true; continue; }
    const again = header && headers > 1 && skeleton(l) === basmalah;
    header = false;
    if (!again) toks.push(...l.replace(/[۝\u202e][٠-٩]*/gu, " $& ").split(/\s+/u).filter(Boolean));
  }
  const out = new Map<string, PrintWord>();
  let i = 0, last: PrintWord | undefined;
  const signs = () => { while (i < toks.length && !LETTER.test(toks[i])) { if (last) last.tail += toks[i]; i++; } };
  for (let k = 0; k < slots.length; k++) {
    signs();
    const slot = slots[k], want = skeleton(words.get(slot)!), next = slots[k + 1];
    let text = toks[i++] ?? "";
    if (slot === WITH_NUN) { out.set(slot, (last = { text: `${text} ${toks[i++]}`, tail: "" })); continue; }
    // a word written apart, or two words written as one
    const alike = () => consonants(text) !== "" && consonants(text) === consonants(words.get(slot)!);
    while (skeleton(text).length < want.length && !alike() && i < toks.length) text += ` ${toks[i++]}`;
    if (skeleton(text) === want || alike()) out.set(slot, (last = { text, tail: "" }));
    else if (next && skeleton(text) === want + skeleton(words.get(next)!)) {
      const cs = Array.from(text);
      let n = 0;
      while (skeleton(cs.slice(0, n).join("")) !== want) n++;
      while (n < cs.length && !LETTER.test(cs[n])) n++;
      out.set(slot, { text: cs.slice(0, n).join(""), tail: "" });
      out.set(next, (last = { text: cs.slice(n).join(""), tail: "" }));
      k++;
    } else throw new Error(`${slot}: the Indo-Pak text has another word there`);
  }
  signs();
  if (i < toks.length) throw new Error(`${toks.length - i} words of the Indo-Pak text are left over`);
  return out;
}

const SIGNS = /[\u06d6-\u06db\u0614\u0615\u0617\u08d5-\u08d7\u08db\u08dd-\u08df\u08e2\u06de\u06e9]/gu;
/** Signs after which the reader goes on: he may stop, and the muṣḥaf writes the words as joined. */
const GO_ON = "\u06d9\u06d6\u0617\u08d5\u06db";
/** Whether the muṣḥaf writes a word as stopped on: an āyah ends there, or its last sign is one to stop at. */
function stops(w: PrintWord): boolean {
  const s = [...(w.text + w.tail).matchAll(SIGNS)].map((m) => m[0]).filter((x) => !"\u06db\u06e9\u08db".includes(x)).at(-1);
  if (/\u06dd/u.test(w.tail)) return s === undefined || !GO_ON.includes(s);
  return s !== undefined && !GO_ON.includes(s);
}
/** A word's text with what the two texts write differently though they mean the same taken out: the pause signs, the joiner,
 *  the kashida, a last yāʾ with dots or without, the order of a small sīn and its sukūn. */
export const plain = (t: string) => t.replace(SIGNS, "").replaceAll("\u034f", "").replaceAll("ى", "ي").replaceAll("ـ", "").replace(/\u06dc\u0652/gu, "\u0652\u06dc");
export const letters = (t: string) => plain(t).replace(/[^\u0621-\u063a\u0641-\u064a]/gu, "");

export interface Compared { same: number; letters: { slot: string; ours: string; print: string }[]; marks: { slot: string; ours: string; print: string }[] }
/** Ḥafṣ's words respelt, read with the stops of the Indo-Pak text itself, against that text. */
export function compare(words: ReadonlyMap<string, string>, print: ReadonlyMap<string, PrintWord>, spell: typeof respell = respell): Compared {
  const out: Compared = { same: 0, letters: [], marks: [] }, slots = [...words.keys()];
  const surah = (s: string) => s.split(":")[0], bare = (s: string) => words.get(s)!.replace(SIGNS, "");
  const stop = (s: string) => s === "1:1:4" || stops(print.get(s)!);
  slots.forEach((slot, k) => {
    const p = slots[k - 1], n = slots[k + 1];
    const before = p && surah(p) === surah(slot) ? bare(p) : null, after = n && surah(n) === surah(slot) ? bare(n) : null;
    const { text } = spell(bare(slot), { before, after, begins: before === null || stop(p), stops: after === null || stop(slot) });
    const ours = plain(text), other = plain(print.get(slot)!.text);
    if (ours === other) out.same++;
    else (letters(ours) === letters(other) ? out.marks : out.letters).push({ slot, ours: text, print: print.get(slot)!.text });
  });
  return out;
}

/** Ḥafṣ's words, slot → text, from the page views of the build. */
export function hafsWords(): Map<string, string> {
  const out = new Map<string, string>();
  for (let p = 1; p <= 604; p++) {
    const v = JSON.parse(readFileSync(need(join(VIEWS, `hafs_p${String(p).padStart(3, "0")}.json`), VIEW_HOW), "utf8")) as PageView;
    for (const l of v.lines) if (l.type === "text") for (const it of l.items) if (it.t === "word") out.set(it.slot, (it.text ?? it.hafs)!);
  }
  return out;
}
export const printWords = (words: ReadonlyMap<string, string>) => align(linesOf(readFileSync(need(TEXT, HOW), "utf8")), words);

if (import.meta.main) {
  const words = hafsWords(), { letters: diff } = compare(words, printWords(words));
  const pairs = new Map<string, { ours: string; print: string; slots: string[] }>();
  for (const d of diff) {
    const bare = (t: string) => letters(t), key = `${bare(d.ours)} ${bare(d.print)}`;
    (pairs.get(key) ?? pairs.set(key, { ours: d.ours, print: d.print, slots: [] }).get(key)!).slots.push(d.slot);
  }
  const rows = [...pairs.values()].sort((a, b) => b.slots.length - a.slots.length);
  const file = join(REPO, "build/indopak_letters.md");
  mkdirSync(join(REPO, "build"), { recursive: true });
  writeFileSync(file, `# Words whose letters the Indo-Pak text writes in another way\n\n${diff.length} words, ${rows.length} pairs. The app keeps Ḥafṣ's own rasm (left).\n\n` +
    `| Times | The app | The Indo-Pak text | Where |\n|---|---|---|---|\n` + rows.map((r) => `| ${r.slots.length} | ${r.ours} | ${r.print} | ${r.slots.slice(0, 6).join(", ")}${r.slots.length > 6 ? ", …" : ""} |\n`).join(""));
  console.log(`${diff.length} words, ${rows.length} pairs → ${file}`);
}
