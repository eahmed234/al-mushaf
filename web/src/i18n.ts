/**
 * The interface's language: English, or Arabic (Settings, "Language"). A sentence is written in English where it is used,
 * `t("Page {0}", 5)`, and that English is its key in src/ar.ts; test/i18n.test.ts holds the two to each other. The Qurʾān's
 * text and the names of the readings are not sentences of the interface: they come from the data, which has both languages
 * (`named`). The sentences that modules make in English alone (their tests hold the words) are put in Arabic by `said`.
 * No DOM but for `translate`, which puts the markup of index.html in the language.
 */
import { AR } from "./ar.ts";
import { TERMS } from "./ar_terms.ts";
import { BOOKS } from "./books.ts";
import { LANG_NAMES, LANG_STORE, readLang, type Lang } from "./lang.ts";

export { LANG_NAMES, LANG_STORE, readLang, type Lang };
let lang: Lang = "en";
export const useLang = (l: Lang) => { lang = l; };
export const isArabic = () => lang === "ar";
export const keepLang = (l: Lang) => { try { localStorage.setItem(LANG_STORE, l); } catch { /* private mode: the device's again */ } };
/** Before anything is drawn: the language, the document's `lang` and `dir`, and the markup in it. */
export function startLang(doc: Document) {
  let kept: string | null = null;
  try { kept = localStorage.getItem(LANG_STORE); } catch { /* private mode: the device's */ }
  useLang(readLang(kept, navigator.languages ?? [navigator.language]));
  doc.documentElement.lang = lang;
  doc.documentElement.dir = isArabic() ? "rtl" : "ltr";
  translate(doc.documentElement);
}

/** Eastern Arabic digits, as the muṣḥaf writes them. */
export const arDigits = (n: number | string) => String(n).replace(/\d/g, (d) => "٠١٢٣٤٥٦٧٨٩"[+d]);
/** A number in the digits of the interface's language. */
export const num = (n: number | string) => (lang === "ar" ? arDigits(n) : String(n));
/** Data in its own language inside an Arabic sentence (a page cited, a count's name): kept together, so that its own
 *  direction does not reorder what is around it. In English, as it is. */
export const iso = (s: string) => (lang === "ar" ? `\u2068${s}\u2069` : s);

/** The sentence in the interface's language, its places {0}, {1} … filled: a number in that language's digits, a string as it
 *  is (the caller escapes it for HTML). A sentence with no Arabic yet is shown in English. */
export function t(en: string, ...args: (string | number)[]): string {
  const s = lang === "ar" ? AR[en] ?? en : en;
  const said = args.length ? s.replace(/\{(\d)\}/g, (_, i) => { const a = args[+i]; return typeof a === "number" ? num(a) : a ?? ""; }) : s;
  return args.length && lang === "ar" ? said.replace(AFTER, "$1أبي ") : said;
}
/** A name that begins with "Abū", after a word that governs it: "برواية أبي الحارث". */
const AFTER = /((?<!\p{L})(?:ب?رواية|قراءة|لـ|عن|مع|عند|من|في|عدّ) ?)أبو /gu;
/** Of a thing the data names in both languages, its name in the interface's; the other where it has only one. */
export const named = (x: { ar?: string | null; en?: string | null } | null | undefined): string =>
  (lang === "ar" ? x?.ar || x?.en : x?.en || x?.ar) ?? "";

/** Of a thing the data names in English alone (an option, a count, a word's end), its name in the interface's language; the English
 *  kept in its own direction where src/ar_terms.ts has none. `Object.hasOwn`: a name of the data is not to find a method. */
export const term = (en: string): string => (lang !== "ar" ? en : Object.hasOwn(TERMS, en) ? TERMS[en] : iso(en));
/** A book of a reading's ways, or a name in a chain of them (the catalogue's `relations.ways`, in Latin letters alone), in
 *  the interface's language: its Arabic is in src/ar.ts under the Latin name. */
export const waySaid = (en: string): string => (lang !== "ar" ? en : Object.hasOwn(AR, en) ? AR[en] : iso(en));
/** A chain of a way, "ʿAmr < Zarʿān < al-Sūsanjirdī and Bakr", its names and joins in the interface's language. */
export const chainSaid = (via: string): string => (lang !== "ar" ? via
  : via.split(" < ").map((step) => step.split(/, | and /).map(waySaid).join(" و")).join(" < "));

/** "n words differ on this page" (`short`: "n differ"), the singular where it is one; `count` as it is to be written. */
export const differSaid = (n: number, count: string, short = false): string =>
  short ? (n === 1 ? t("1 differs") : t("{0} differ", count)) : (n === 1 ? t("1 word differs on this page") : t("{0} words differ on this page", count));

// --- the names of the readers ------------------------------------------------------------------------------------------

/** The qurrāʾ in Arabic, by the ids of site.json (data/readers.yaml `qurra`, and `ruwat` for Khalaf al-ʿĀshir). */
const QARI_AR: Readonly<Record<string, string>> = {
  nafi: "نافع", ibn_kathir: "ابن كثير", abu_amr: "أبو عمرو", ibn_amir: "ابن عامر", asim: "عاصم", hamzah: "حمزة", kisai: "الكسائي",
  abu_jafar: "أبو جعفر", yaqub: "يعقوب", khalaf_ashir: "خلف العاشر",
};
/** A qāriʾ's name; `en`: as site.json writes it. */
export const saidQari = (qari: string, en: string) => (lang === "ar" ? QARI_AR[qari] ?? en : en);
/** "Warsh ʿan Nāfiʿ": in Arabic the rāwī's name of the data, ʿan his qāriʾ unless it says so already. */
export const saidFull = (r: { full: string; ar: string; qari: string }) => (lang !== "ar" ? r.full
  : r.ar.includes(" عن ") ? r.ar : `${r.ar} عن ${(QARI_AR[r.qari] ?? "").replace(/^أبو /, "أبي ")}`);

// --- what modules say in English alone ---------------------------------------------------------------------------------

/** Such a sentence in the interface's language: found by its words and said again with `t`; the sentence itself where it
 *  is not one of these. test/i18n.test.ts holds each to the module's own. */
export const said = (s: string): string => {
  for (const [form, again] of SAID) { const m = form.exec(s); if (m) return again(m); }
  return s;
};
const SAID: readonly (readonly [RegExp, (m: RegExpExecArray) => string])[] = [
  // madd_reader.ts: the notices and the key's words
  [/^no maddah$/, () => t("no maddah")],
  [/^the ordinary maddah$/, () => t("the ordinary maddah")],
  [/^a sign of its own$/, () => t("a sign of its own")],
  [/^full square: taghlīẓ, a heavy lām$/, () => t("full square: taghlīẓ, a heavy lām")],
  [/^empty square: tarqīq, a light rāʾ$/, () => t("empty square: tarqīq, a light rāʾ")],
  // reader/legend.ts: the Key's line where al-lāt's light lām is drawn
  [/^empty square: tarqīq, a light rāʾ or lām$/, () => t("empty square: tarqīq, a light rāʾ or lām")],
  // shawahid.ts: the line that names a verse
  [/^(Agrees with (?:Nāfiʿ|Abū ʿAmr|his narration from Ḥamzah): )?(al-Shāṭibiyyah|al-Durrah) ([\d, –]+)$/, (m) => {
    const verse = `${m[2] === "al-Durrah" ? t("al-Durrah") : t("al-Shāṭibiyyah")} ${lang === "ar" ? pagesOf(m[3]) : m[3]}`;
    return m[1] === undefined ? verse : m[1].includes("Nāfiʿ") ? t("Agrees with Nāfiʿ: {0}", verse)
      : m[1].includes("ʿAmr") ? t("Agrees with Abū ʿAmr: {0}", verse) : t("Agrees with his narration from Ḥamzah: {0}", verse);
  }],
  // card.ts and options.ts: where a word is
  [/^(?:Āyah|Ḥafṣ) \d+:\d+(?: · .*)?$/, (m) => m[0].split(" · ").map((part) => {
    const [, what, n] = /^(Āyah|word|Ḥafṣ’s count|Ḥafṣ) ([\d:]+)$/.exec(part) ?? [];
    if (what) return what === "Āyah" ? t("Āyah {0}", num(n)) : what === "word" ? t("word {0}", num(n))
      : what === "Ḥafṣ" ? t("Ḥafṣ {0}", num(n)) : t("Ḥafṣ’s count {0}", num(n));
    const count = /^(.+) count$/.exec(part)?.[1];
    return count === undefined ? term(part) : t("{0} count", term(count));
  }).join(" · ")],
  [/^(\d+:\d+) \(Ḥafṣ (\d+:\d+)\)$/, (m) => `${num(m[1])} (${t("Ḥafṣ {0}", num(m[2]))})`],
  [/^\d+:\d+$/, (m) => num(m[0])],
  // link.ts
  [/^The link names “(.*)”, which is not a rāwī here\. Showing (.*) instead\.$/, (m) => t("The link names “{0}”, which is not a rāwī here. Showing {1} instead.", iso(m[1]), m[2])],
  [/^The link is to an experimental reading, which Settings turns on\. Showing (.*) instead\.$/, (m) => t("The link is to an experimental reading, which Settings turns on. Showing {0} instead.", m[1])],
  [/^The experimental reading did not load\. Check the connection\. Showing (.*) instead\.$/, (m) => t("The experimental reading did not load. Check the connection. Showing {0} instead.", m[1])],
  // store.ts: what a sync found, and a stored state it cannot read
  [/^Update failed: (.*)$/s, (m) => t("Update failed: {0}", iso(m[1]))],
  [/^updated: (\d+) files downloaded \((\d+) files in all\)\. Close and reopen the app to use them\.$/, (m) =>
    t("updated: {0} files downloaded ({1} files in all). Close and reopen the app to use them.", +m[1], +m[2])],
  [/^(.*)\. Close and reopen the app to use them\.$/s, (m) => t("{0}. Close and reopen the app to use them.", iso(m[1]))],
  [/^Readings are up to date\.$/, () => t("Readings are up to date.")],
  [/^Offline or too slow: using the readings already in the app\. \((.*)\)$/s, (m) => t("Offline or too slow: using the readings already in the app. ({0})", iso(m[1]))],
  [/^This version of the app is too old: update it\. The built-in readings still work\.$/, () => t("This version of the app is too old: update it. The built-in readings still work.")],
  [/^the stored state is unreadable \((.*)\); the stored readings are not used$/s, (m) => t("the stored state is unreadable ({0}); the stored readings are not used", iso(m[1]))],
  // version.ts (an identifier: its digits stay Western)
  [/^Readings: v(\d+), no build id$/, (m) => t("Readings: v{0}, no build id", m[1])],
  [/^Readings: v(\d+)(\.\d+\.\d+)? · (.*?)(\+local edits)? · built (.*)$/, (m) => t("Readings: v{0} · {1}{2} · built {3}", m[1] + (m[2] ?? ""), iso(m[3]), m[4] ? t("+local edits") : "", iso(m[5]))],
];
/** Pages or verses, "75, 80-82", in Arabic. */
const pagesOf = (s: string) => num(s).replace(/, /g, "، ");
/** A line of pages cited (options.ts `citeLine`), as a reader reads it: each book by its name (src/books.ts). */
export const saidCites = (line: string) => (!line ? line : line.split(" · ").map((c) => {
  if (c === "as Ḥafṣ") return t("as Ḥafṣ");
  const [, slug, pages] = /^([a-z][a-z\d./_-]*)(?: ([\d, –-]+))?$/.exec(c) ?? [];
  if (!slug || !Object.hasOwn(BOOKS, slug)) return lang === "ar" ? iso(c) : c;
  const name = BOOKS[slug][lang === "ar" ? "ar" : "en"], said = pages?.replace(/-/g, "–");
  return said === undefined ? name : `${name} ${lang === "ar" ? pagesOf(said) : said}`;
}).join(" · "));

/** The attributes of the markup that a person reads or hears. */
export const SPOKEN = ["aria-label", "title", "placeholder"] as const;
/** The markup's sentences put in Arabic, once, before anything is shown: each text and each of `SPOKEN`, but what is Arabic
 *  already and what `data-no-t` marks. */
export function translate(root: ParentNode & Node) {
  if (lang !== "ar") return;
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    const text = n.nodeValue!, key = text.replace(/\s+/g, " ").trim();
    if (!key || !Object.hasOwn(AR, key) || (n.parentElement?.closest("[data-no-t], script, style"))) continue;
    n.nodeValue = text.replace(/^(\s*)[\s\S]*?(\s*)$/, (_, a: string, b: string) => a + AR[key] + b);
  }
  for (const a of SPOKEN) for (const el of root.querySelectorAll(`[${a}]`)) {
    const v = el.getAttribute(a)!;
    if (Object.hasOwn(AR, v)) el.setAttribute(a, AR[v]);
  }
}
