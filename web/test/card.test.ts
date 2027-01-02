/** The word card (src/card.ts), over real page views: its rules, and its "where" line, the rāwī's āyah and the word's place in it. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { cardRules, farshSentence, placeHtml, placeLine, wordPlace } from "../src/card.ts";
import { verseOf, type Item, type PageView } from "../src/layout.ts";
import { loadView } from "../scripts/node.ts";
import { CONTACT, mailUrl } from "../src/name.ts";
import { reportBody, reportUrl, type Report } from "../src/share.ts";

const words = (v: PageView) => v.lines.flatMap((l) => (l.type === "text" ? l.items : []));

test("under Ḥafṣ's count the word is the slot's own, on the whole page", () => {
  const v = loadView("hafs", 3);
  let n = 0;
  for (const it of words(v)) if (it.t === "word") {
    const [s, a, k] = it.slot.split(":").map(Number);
    assert.deepEqual(wordPlace(v, it.slot), { surah: s, ayah: a, word: k, hafs: `${s}:${a}` }, it.slot);
    n++;
  }
  assert.ok(n > 40);
});

test("another count: the rāwī's āyah, and the word counted from that āyah's own start", () => {
  const v = loadView("warsh", 3);
  const items = words(v);
  const end = items.findIndex((x) => x.t === "ayah");
  const after = items.slice(end + 1).filter((x) => x.t === "word");
  for (const [i, it] of after.slice(0, 3).entries()) {
    const p = wordPlace(v, it.slot);
    assert.equal(p.word, i + 1, it.slot);
    assert.equal(p.ayah, verseOf(v, it.slot));
    assert.notEqual(`${p.surah}:${p.ayah}`, p.hafs, "page 3 of Warsh is one behind Ḥafṣ");
  }
  // before the first āyah end the page does not show where the āyah began: no number unless the index says it began here
  const first = items[1];
  assert.equal(wordPlace(v, first.slot).word, null);
  assert.equal(wordPlace(v, first.slot, false).word, null);
  assert.equal(wordPlace(v, first.slot, true).word, 2);
});

test("the line names the count only where its āyah is not Ḥafṣ's", () => {
  assert.equal(placeLine({ surah: 2, ayah: 14, word: 9, hafs: "2:14" }, "al-Kūfī"), "Āyah 2:14 · word 9");
  assert.equal(placeLine({ surah: 2, ayah: 13, word: 9, hafs: "2:14" }, "al-Madanī al-akhīr"), "Āyah 2:13 · word 9 · al-Madanī al-akhīr count · Ḥafṣ’s count 2:14");
  assert.equal(placeLine({ surah: 2, ayah: 13, word: null, hafs: "2:14" }, undefined), "Āyah 2:13 · Ḥafṣ’s count 2:14");
  assert.equal(placeLine({ surah: 2, ayah: null, word: null, hafs: "2:14" }, "x"), "Ḥafṣ 2:14");
  // each part says what it is
  const bare = (line: string) => line.split(" · ").filter((x) => !/^(?:Āyah |word )| count(?: \d+:\d+)?$/.test(x));
  assert.deepEqual(bare(placeLine({ surah: 2, ayah: 13, word: 9, hafs: "2:14" }, "al-Madanī al-akhīr")), []);
  assert.deepEqual(bare("Āyah 2:13 · word 9 · al-Madanī al-akhīr · Ḥafṣ 2:14"), ["al-Madanī al-akhīr", "Ḥafṣ 2:14"], "broken: the line as it was");
});

test("on the card a part of the place line never breaks inside", () => {
  /** The places where the markup's text may break, but between parts. */
  const inside = (html: string) => html.replace(/<span style="white-space:nowrap">[^<]*<\/span>/g, "").replace(/\u00a0· /g, "").length;
  const line = placeLine({ surah: 2, ayah: 13, word: 9, hafs: "2:14" }, "al-Madanī al-akhīr");
  assert.equal(inside(placeHtml(line, (s) => s)), 0);
  assert.equal(placeHtml(line, (s) => s).split("</span>").length - 1, 4);
  assert.ok(inside(line) > 0, "broken: the line as one text");
});

test("the card says of the farsh what is true of any rāwī", () => {
  const one = "Farsh: the readers differ on the word itself here.";
  assert.equal(farshSentence(null, true, false), one, "a farsh word with no choice");
  assert.equal(farshSentence(null, false, true), one, "a word with a verse that is not marked");
  assert.equal(farshSentence(2, true, true), "Farsh: 2 ways to read the word itself:", "broken: a choice is not told as a word with none");
  assert.equal(farshSentence(null, false, false), null, "broken: a word with neither says nothing");
});

test("the card of a marked word names what its mark stands for, a rule kept on the neighbour too", () => {
  type W = Extract<Item, { t: "word" }>;
  const own = (v: PageView, w: W) => v.rules.filter((x) => x.slot === w.slot);
  /** Marks with no rule on the card, over the marked words of these pages. */
  const unnamed = (rulesOf: (v: PageView, w: W) => { id: number }[]) => {
    let marked = 0, bad = 0;
    for (const [rawi, page] of [["warsh", 264], ["khalaf_an_hamzah", 3], ["khalaf_an_hamzah", 440], ["susi", 5], ["bazzi", 3], ["duri_kisai", 14]] as const) {
      const v = loadView(rawi, page);
      for (const w of words(v)) if (w.t === "word" && w.marks?.length) {
        marked++;
        const has = new Set(rulesOf(v, w).map((x) => x.id));
        if (w.marks.some((m) => !has.has(m.rule))) bad++;
      }
    }
    assert.ok(marked > 50, String(marked));
    return bad;
  };
  assert.equal(unnamed(cardRules), 0);
  assert.ok(unnamed(own) > 10, "broken input: the word's own rules alone, as the card was");
  // each rule once, and which neighbour it is read with
  const at = (rawi: string, page: number, slot: string) => { const v = loadView(rawi, page); return cardRules(v, words(v).find((x): x is W => x.t === "word" && x.slot === slot)!); };
  const naql = at("warsh", 264, "15:33:2");
  assert.deepEqual(naql[0] && [naql[0].cat, naql[0].slot, naql[0].with, naql[0].differs], ["naql_word", "15:33:3", "next", true]);
  assert.equal(new Set(naql.map((x) => x.id)).size, naql.length);
  assert.equal(at("warsh", 264, "15:33:3").find((x) => x.cat === "naql_word")?.with, null);
  assert.equal(at("bazzi", 3, "2:10:3").find((x) => x.cat === "silah_mim")?.with, "before");
});

test("the head keeps a gap under its names, where the body scrolled under it is cut off", () => {
  const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
  const gap = (text: string) => Number(/#card \.ch \{[^}]*padding-block: \d+px (\d+)/.exec(text)?.[1]);
  assert.ok(gap(css) >= 4, `${gap(css)} px`);
  assert.equal(gap(css.replace("padding-block: 8px 6px", "padding-block: 8px 0")), 0, "broken input: a line cut off against the names");
});

const MAIL: Report = { rawi: "Warsh ʿan Nāfiʿ", page: "page 3, 15 lines", place: "Āyah 2:8 · word 3 [2:8:3]", word: "x & y?", choices: ["a: b #1"], stop: null, shown: "madinah script", version: "v %" };
/** What keeps a mail link from saying a report to the project, and no more than it. */
function mailFaults(link: string, r: Report): string[] {
  const out: string[] = [];
  const m = /^mailto:([^?]*)\?subject=([^&#? \n]*)&body=([^&#? \n]*)$/.exec(link);
  if (!m) return ["not an address, a subject and a body, each encoded"];
  if (m[1] !== CONTACT) out.push("address");
  if (decodeURIComponent(m[2]) !== `${r.rawi}, ${r.place}`) out.push("subject");
  if (decodeURIComponent(m[3]) !== reportBody(r).replace(/\n/g, "\r\n")) out.push("body");
  return out;
}

test("a report by mail goes to the project, named as the form names it, with what \"Copy the details\" copies", () => {
  const link = mailUrl(MAIL, reportBody(MAIL));
  assert.deepEqual(mailFaults(link, MAIL), []);
  assert.equal(new URL(reportUrl(MAIL)).searchParams.get("title"), `${MAIL.rawi}, ${MAIL.place}`);
  assert.deepEqual(mailFaults(link.replace(CONTACT, "someone@example.com"), MAIL), ["address"]);
  assert.deepEqual(mailFaults(link.slice(0, link.indexOf("&body=")) + `&body=${reportBody(MAIL)}`, MAIL), ["not an address, a subject and a body, each encoded"]);
  assert.deepEqual(mailFaults(link + "&cc=x%40example.com", MAIL), ["not an address, a subject and a body, each encoded"]);
});
