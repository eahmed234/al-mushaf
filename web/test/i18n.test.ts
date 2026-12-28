/** The interface's sentences and their Arabic (src/i18n.ts, src/ar.ts): every `t()` of the sources and every text of
 *  index.html has its Arabic, no entry is left over, both have the same places, and what a module says in English alone
 *  is said by i18n.ts in the same words. Each check is a function, held to a broken input it catches. New Arabic is not put
 *  in the app before the maintainer has read it: it waits here (`AWAITING_ARABIC`), and the app shows the English. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import ts from "typescript";
import { AR } from "../src/ar.ts";
import { chainSaid, waySaid } from "../src/i18n.ts";
import type { Ways } from "../src/ways.ts";
import { TERMS } from "../src/ar_terms.ts";
import { BOOKS } from "../src/books.ts";
import { arDigits, iso, readLang, said, saidCites, saidFull, saidQari, SPOKEN, t, term, useLang } from "../src/i18n.ts";
import { placeLine, type WordPlace } from "../src/card.ts";
import { unknownRawiNotice } from "../src/link.ts";
import { KEY_SIGNS, KEY_SQUARES } from "../src/madd_reader.ts";
import { citeLine, placeOf } from "../src/options.ts";
import { shahidLine, THREE, type Shahid } from "../src/shawahid.ts";
import { syncLine, type SyncOutcome } from "../src/store.ts";
import type { DataIndex, StopFile } from "../src/readings.ts";
import { slimCatalogue, type SlimCatalogue } from "../src/publish.ts";
import { publishedFile, publishedIndex } from "../scripts/node.ts";
import { versionLine } from "../src/version.ts";
import { buildRuwat } from "../src/ruwat.ts";

const SRC = new URL("../src/", import.meta.url);
const INDEX = readFileSync(new URL("../index.html", import.meta.url), "utf8");
/** These run what is at their top level after the language is set (`startLang`). */
const ENTRIES = new Set(["demo.ts", "app.ts"]);

/** The keys of a source's `t()` calls, and what would keep one from being read or translated. */
function scan(name: string, text: string): { keys: string[]; problems: string[] } {
  const src = ts.createSourceFile(name, text, ts.ScriptTarget.Latest, true);
  const keys: string[] = [], problems: string[] = [];
  const own = name === "i18n.ts";
  const uses = own || src.statements.some((s) => ts.isImportDeclaration(s) && (s.moduleSpecifier as ts.StringLiteral).text === "./i18n.ts"
    && s.importClause?.namedBindings !== undefined && ts.isNamedImports(s.importClause.namedBindings)
    && s.importClause.namedBindings.elements.some((e) => (e.propertyName ?? e.name).text === "t"));
  if (!uses) return { keys, problems };
  const bad = (n: ts.Node, what: string) => problems.push(`${name}:${src.getLineAndCharacterOfPosition(n.getStart()).line + 1}: ${what}`);
  const walk = (n: ts.Node, inFunction: boolean) => {
    if (ts.isIdentifier(n) && n.text === "t") {
      const p = n.parent;
      if (ts.isCallExpression(p) && p.expression === n) {
        const a = p.arguments[0];
        if (a && (ts.isStringLiteral(a) || ts.isNoSubstitutionTemplateLiteral(a))) keys.push(a.text);
        else bad(p, `t() of something that is not a literal: ${p.getText().slice(0, 60)}`);
        if (!inFunction && !ENTRIES.has(name)) bad(p, "a t() run at import, before the language is set");
      } else if (ts.isImportSpecifier(p)) {
        if (p.name.text !== "t" || p.propertyName) bad(n, "t() imported under another name");
      } else if ((ts.isVariableDeclaration(p) || ts.isParameter(p) || ts.isBindingElement(p) || ts.isFunctionDeclaration(p)) && p.name === n) {
        if (!(own && ts.isFunctionDeclaration(p))) bad(n, "another `t` here hides t()");
      } else if (!((ts.isPropertyAccessExpression(p) && p.name === n) || (ts.isPropertyAssignment(p) && p.name === n) || (ts.isPropertySignature(p) && p.name === n))) {
        bad(n, "t handed on: its keys cannot be read");
      }
    }
    ts.forEachChild(n, (c) => walk(c, inFunction || ts.isFunctionLike(n)));
  };
  walk(src, false);
  return { keys, problems };
}

/** What `translate` would look up in the markup: each text and each spoken attribute, but where the element or one over it
 *  is for `?dev`, is not translated (`data-no-t`), is Arabic already, or shows only without scripts; and what holds no
 *  Latin letter (numbers, signs, Arabic). */
function markupKeys(html: string): string[] {
  const body = html.replace(/<!--[\s\S]*?-->/g, "").replace(/<(script|style)\b[\s\S]*?<\/\1>/g, "");
  const out: string[] = [], stack: { tag: string; skip: boolean }[] = [];
  const word = (s: string) => /\p{Script=Latin}/u.test(s);
  const TAG = /<(\/?)([a-zA-Z][\w-]*)((?:\s+[^\s"'>/=]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'>]+))?)*)\s*(\/?)>|<![^>]*>/g;
  const VOID = new Set(["meta", "link", "input", "br", "img", "hr"]);
  let at = 0;
  const text = (s: string) => {
    const key = s.replace(/\s+/g, " ").trim();
    if (/&[#\w]+;/.test(key)) throw new Error(`an entity in the markup's text: ${key}`);
    if (word(key) && !stack.some((x) => x.skip)) out.push(key);
  };
  for (const m of body.matchAll(TAG)) {
    text(body.slice(at, m.index));
    at = m.index + m[0].length;
    const [, close, tag, attrs, selfClosed] = m;
    if (!tag) continue;
    if (close) { const i = stack.map((x) => x.tag).lastIndexOf(tag); if (i >= 0) stack.length = i; continue; }
    const got = new Map([...attrs.matchAll(/([^\s"'>/=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?/g)].map((a) => [a[1], a[2] ?? a[3] ?? a[4] ?? ""]));
    const skip = tag === "noscript" || got.has("data-no-t") || got.get("lang") === "ar" || /(^| )dev-only( |$)/.test(got.get("class") ?? "");
    if (!skip && !stack.some((x) => x.skip)) for (const a of SPOKEN) { const v = got.get(a); if (v !== undefined && word(v)) out.push(v); }
    if (!selfClosed && !VOID.has(tag)) stack.push({ tag, skip });
  }
  text(body.slice(at));
  return out;
}

/** Words a stylesheet writes on the page: `translate` cannot reach them. */
const cssWords = (html: string): string[] => [...html.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/g)]
  .flatMap((s) => [...s[1].matchAll(/content:\s*"([^"]*)"/g)].map((m) => m[1]).filter((w) => /\p{Script=Latin}{2}/u.test(w)));

const missing = (keys: readonly string[], table: Readonly<Record<string, string>>) => [...new Set(keys)].filter((k) => !Object.hasOwn(table, k));
const unused = (table: Readonly<Record<string, string>>, keys: readonly string[]) => { const used = new Set(keys); return Object.keys(table).filter((k) => !used.has(k)); };
const places = (s: string) => [...new Set(s.match(/\{\d\}/g) ?? [])].sort().join();
/** Entries that are not Arabic, or whose places are not their key's. */
const wrong = (table: Readonly<Record<string, string>>) => Object.entries(table)
  .filter(([k, v]) => places(k) !== places(v) || !/[\u0600-\u06ff]/.test(v)).map(([k]) => k);

/** New sentences, and new names of the data that the interface shows, each with the Arabic proposed for it. The maintainer
 *  reads it; then a sentence or a name of a way moves to src/ar.ts, and an option's name to src/ar_terms.ts. */
const AWAITING_ARABIC: Readonly<Record<string, string>> = {
  // Settings, "Experimental" (index.html, demo.ts)
  "Experimental": "تجريبي",
  "Other ways of Ḥafṣ (al-Ṭayyibah)": "طرق أخرى لحفص (الطيبة)",
  "Unfinished, and not checked by a teacher. Some ways and rulings are missing, and some may be wrong. Do not learn or recite from it. Needs a connection.":
    "غير مكتمل، ولم يراجعه معلّم. بعض الطرق والأحكام ناقص، وقد يكون بعضها خطأ. لا تتعلّم منه ولا تقرأ به. يحتاج إلى اتصال.",
  "Loading…": "جارٍ التحميل…",
  "It did not load. Check the connection and try again.": "لم يتم التحميل. تحقّق من الاتصال وحاول مرة أخرى.",
  // the choices (src/beside.ts, src/ways.ts)
  "Ṭarīq": "الطريق",
  "Experimental and unfinished: do not learn or recite from it.": "تجريبي وغير مكتمل: لا تتعلّم منه ولا تقرأ به.",
  "Read so in {0} ({1} of {2} ways)": "هكذا في {0} ({1} من {2} طريقًا)",
  "Read so in {0} and {1} more ({2} of {3} ways)": "هكذا في {0} و{1} غيرها ({2} من {3} طريقًا)",
  "No one way has this with {0}.": "لا تجتمع مع {0} في طريق واحد.",
  "It is in {0}.": "وهو في {0}.",
  "It is in {0} and {1} more.": "وهو في {0} و{1} غيرها.",
  // a link to such a reading (src/i18n.ts `said`)
  "The link is to an experimental reading, which Settings turns on. Showing {0} instead.": "الرابط لقراءة تجريبية تُفعَّل من الإعدادات. المعروض: {0}.",
  "The experimental reading did not load. Check the connection. Showing {0} instead.": "لم يتم تحميل القراءة التجريبية. تحقّق من الاتصال. المعروض: {0}.",
  // the options only Ḥafṣ by al-Ṭayyibah has (the catalogue's labels)
  "sakt on the mawṣūl": "السكت على الموصول",
  "sakt on a sākin before a hamzah in the same word, no madd letter": "السكت على ساكن تليه همزة في الكلمة نفسها، وليس حرف مد",
  "ghunnah of nūn/tanwīn before lām and rāʾ": "غنة النون الساكنة والتنوين عند اللام والراء",
  "nūn sākinah or tanwīn before the lām or rāʾ of the next word, read joined": "النون الساكنة أو التنوين قبل لام أو راء في الكلمة التالية، وصلًا",
  // its books (the catalogue's `relations.ways`; the titles as al-Rawḍ al-Naḍīr 155-158 writes them)
  "Ghāyat al-Ikhtiṣār (Abū al-ʿAlāʾ)": "غاية الاختصار (أبو العلاء)",
  "Rawḍat al-Muʿaddil": "روضة المعدل",
  "Talkhīṣ al-ʿIbārāt (Ibn Ballīmah)": "تلخيص العبارات (ابن بليمة)",
  "al-Dānī on Abū al-Fatḥ (Jāmiʿ al-Bayān)": "الداني عن أبي الفتح (جامع البيان)",
  "al-Irshād (Abū al-ʿIzz)": "الإرشاد (أبو العز)",
  "al-Jāmiʿ (Ibn Fāris al-Khayyāṭ)": "الجامع (ابن فارس الخياط)",
  "al-Kifāyah al-Kubrā (Abū al-ʿIzz)": "الكفاية الكبرى (أبو العز)",
  "al-Kifāyah fī al-Sitt (Sibṭ al-Khayyāṭ)": "الكفاية في الست (سبط الخياط)",
  "al-Kāmil (al-Hudhalī)": "الكامل (الهذلي)",
  "al-Miṣbāḥ (Abū al-Karam)": "المصباح (أبو الكرم)",
  "al-Mubhij (Sibṭ al-Khayyāṭ)": "المبهج (سبط الخياط)",
  "al-Mustanīr (Ibn Siwār)": "المستنير (ابن سوار)",
  "al-Rawḍah (Abū ʿAlī al-Mālikī)": "الروضة (أبو علي المالكي)",
  "al-Tadhkirah (Ṭāhir b. Ghalbūn)": "التذكرة (طاهر بن غلبون)",
  "al-Tajrīd (Ibn al-Faḥḥām)": "التجريد (ابن الفحام)",
  "al-Taysīr (al-Dānī)": "التيسير (الداني)",
  "al-Tidhkār (Ibn Shīṭā)": "التذكار (ابن شيطا)",
  "al-Wajīz (al-Ahwāzī)": "الوجيز (الأهوازي)",
  // the names in its chains
  "Abū Ṭāhir": "أبو طاهر",
  "Bakr": "بكر",
  "Ibn al-Khalīl": "ابن الخليل",
  "Ibn al-ʿAllāf": "ابن العلاف",
  "Zarʿān": "زرعان",
  "al-Fārisī": "الفارسي",
  "al-Fīl": "الفيل",
  "al-Hāshimī": "الهاشمي",
  "al-Khabbāzī": "الخبازي",
  "al-Khayyāṭ": "الخياط",
  "al-Kārizīnī": "الكارزيني",
  "al-Maṣāḥifī": "المصاحفي",
  "al-Milanjī": "الملنجي",
  "al-Nahrawānī": "النهرواني",
  "al-Sūsanjirdī": "السوسنجردي",
  "al-Ushnānī": "الأشناني",
  "al-Walī": "الولي",
  "al-ʿAṭṭār": "العطار",
  "al-Ḥammāmī": "الحمامي",
  "al-Ṭabarī": "الطبري",
  "ʿAbd al-Bāqī al-Khurāsānī": "عبد الباقي الخراساني",
  "ʿAbd al-Salām": "عبد السلام",
  "ʿAmr": "عمرو",
  "ʿUbayd": "عبيد",
  "Ṭāhir b. Ghalbūn": "طاهر بن غلبون",
};
/** Every sentence's and name's Arabic, the app's and the proposed. */
const PROPOSED = { ...AR, ...AWAITING_ARABIC };

/** The names the interface shows of the data of the readings beside the twenty: its books and the names in their chains,
 *  and its options' own. */
const besideData = slimCatalogue(JSON.parse(readFileSync(new URL("../../build/pack/options/hafs-tayyibah.json", import.meta.url), "utf8")));
const WAYS = (besideData.relations as { ways?: Ways }).ways!.ways;
const WAY_NAMES = [...new Set(WAYS.flatMap((w) => [w.name, ...w.via.split(/ < |, | and /)]))];
const OPTION_NAMES = [...new Set(besideData.keys.flatMap((k) => [k.label, k.sublabel].filter((x): x is string => !!x)))].filter((x) => !Object.hasOwn(TERMS, x));
/** Proposals that stand for nothing: unused, or in the app already. */
const stale = (awaiting: Readonly<Record<string, string>>, used: readonly string[]) => {
  const at = new Set(used);
  return Object.keys(awaiting).filter((k) => !at.has(k) || Object.hasOwn(AR, k) || Object.hasOwn(TERMS, k));
};

const scans = readdirSync(SRC).filter((f) => f.endsWith(".ts") && f !== "ar.ts").map((f) => scan(f, readFileSync(new URL(f, SRC), "utf8")));
const sourceKeys = scans.flatMap((s) => s.keys);
const allKeys = [...sourceKeys, ...markupKeys(INDEX)];

test("every t() is of a literal, none is hidden by another `t`, none runs before the language is set", () => {
  assert.deepEqual(scans.flatMap((s) => s.problems), []);
  assert.ok(sourceKeys.length > 100, `only ${sourceKeys.length} t() calls found`);
  const of = (body: string, name = "x.ts") => scan(name, `import { t } from "./i18n.ts";\n${body}`).problems.join();
  assert.match(of(`const say = (s: string) => t(s);`), /not a literal/);
  assert.match(of("const say = (n: number) => t(`page ${n}`);"), /not a literal/);
  assert.match(of(`addEventListener("keydown", (e) => { const t = e.target; return t; });`), /hides t/);
  assert.match(of(`const f = [1].map((t) => t + 1);`), /hides t/);
  assert.match(of(`const f = () => ["a"].map(t);`), /handed on/);
  assert.match(of(`export const NOTICE = t("Loading");`), /before the language/);
  assert.equal(of(`export const NOTICE = t("Loading");`, "demo.ts"), "");
  assert.equal(of(`const say = () => ({ t: 1 }.t) + t("Loading");`), "");
});

test("every sentence of the sources and of index.html has its Arabic", () => {
  assert.deepEqual(missing(allKeys, PROPOSED), []);
  assert.deepEqual(missing([...allKeys, "A sentence with no Arabic"], PROPOSED), ["A sentence with no Arabic"]);
  assert.deepEqual(cssWords(INDEX), []);
  assert.deepEqual(cssWords(`<style>.a::after { content: " · reading"; } .b::before { content: "✓ "; }</style>`), [" · reading"]);
  const html = `<title>al-X</title><noscript><p>no script</p></noscript><div aria-label="Which one"><span class="dev-only">dev <b>too</b></span>
    <button data-no-t>English</button><span lang="ar">س ص</span><input placeholder="1"><svg><path d="M0"/></svg><b>Page <i>4</i> of</b></div>`;
  assert.deepEqual(markupKeys(html), ["al-X", "Which one", "Page", "of"]);
});

test("no entry is left over", () => {
  const used = [...allKeys, ...WAY_NAMES];
  assert.deepEqual(unused(AR, used), []);
  assert.deepEqual(unused({ ...AR, "Nothing says this": "لا شيء" }, used), ["Nothing says this"]);
  assert.deepEqual(stale(AWAITING_ARABIC, [...used, ...OPTION_NAMES]), []);
  // broken inputs: a proposal no sentence has, and one the app has already
  assert.deepEqual(stale({ "Nothing says this": "لا شيء", "Go to": "انتقال" }, ["Go to"]), ["Nothing says this", "Go to"]);
});

test("every name of the readings beside the twenty has its Arabic, or one proposed, and is said by it", () => {
  assert.ok(WAY_NAMES.length > 30 && OPTION_NAMES.length > 0, `${WAY_NAMES.length} names, ${OPTION_NAMES.length} options`);
  assert.deepEqual(missing(WAY_NAMES, PROPOSED), []);
  assert.deepEqual(missing(OPTION_NAMES, AWAITING_ARABIC), []);
  assert.deepEqual(missing([...WAY_NAMES, "al-Kitāb (nobody)"], PROPOSED), ["al-Kitāb (nobody)"]);
  const chain = "ʿAmr < Zarʿān < al-Sūsanjirdī and Bakr";
  assert.deepEqual([chainSaid(chain), waySaid("al-Shāṭibiyyah")], [chain, "al-Shāṭibiyyah"]);
  useLang("ar");
  try {
    // (in Arabic the app has a name once it is in src/ar.ts; until then it is kept apart, in its own direction)
    assert.equal(waySaid("al-Shāṭibiyyah"), AR["al-Shāṭibiyyah"]);
    assert.equal(waySaid("al-Kitāb"), iso("al-Kitāb"));
    assert.equal(chainSaid("a < b and c"), `${iso("a")} < ${iso("b")} و${iso("c")}`);
  } finally { useLang("en"); }
});

test("each entry is Arabic and has its key's places", () => {
  assert.deepEqual(wrong(AR), []);
  assert.deepEqual(wrong(AWAITING_ARABIC), []);
  assert.deepEqual(wrong({ "{0} of {1}": "{0} من {1}", "{0} ways": "طرق", "Go": "Go", "Page {0}": "صفحة {1}", "{0}, {1}": "{1}، {0}" }), ["{0} ways", "Go", "Page {0}"]);
});

test("the language: the one kept, else the first of the device's that the app has", () => {
  const cases: [unknown, string[], string][] = [["ar", ["en-US"], "ar"], ["en", ["ar-SA"], "en"], [null, ["ar-EG"], "ar"], [null, ["fr-FR"], "en"], ["de", [], "en"],
    [null, ["fr-FR", "ar", "en"], "ar"], [null, ["ur-PK", "en-GB", "ar-SA"], "en"], [null, ["arn", "AR-eg"], "ar"]];
  const wrong = (of: typeof readLang) => cases.filter(([kept, device, want]) => of(kept, device) !== want).map(([, device]) => device.join());
  assert.deepEqual(wrong(readLang), []);
  assert.deepEqual(wrong((kept, device) => readLang(kept, device.slice(0, 1))), ["fr-FR,ar,en", "arn,AR-eg"], "broken: the device's first alone");
});

test("English is unchanged, and in Arabic a number given as a number takes Arabic digits", () => {
  assert.equal(t("page {0}", 25), "page 25");
  assert.equal(iso("wafi 75"), "wafi 75");
  useLang("ar");
  try {
    assert.equal(t("page {0}", 25), AR["page {0}"].replace("{0}", "٢٥"));
    assert.equal(t("page {0}", "25"), AR["page {0}"].replace("{0}", "25"));
    assert.equal(iso("wafi 75"), "\u2068wafi 75\u2069");
    assert.equal(arDigits("2:14"), "٢:١٤");
  } finally { useLang("en"); }
});

test("a reader whose name begins with Abū is named as Arabic names him after a preposition, in every sentence", () => {
  useLang("ar");
  try {
    const name = "أبو الحارث";
    assert.equal(t("Read with {0}", name), AR["Read with {0}"].replace("{0}", "أبي الحارث"));
    assert.equal(t("{0}’s default reading", name), AR["{0}’s default reading"].replace("{0}", "أبي الحارث"));
    assert.equal(t("{0} follows your {1}.", name, "x"), AR["{0} follows your {1}."].replace("{0}", name).replace("{1}", "x"), "the subject of a sentence stays as it is");
    // no sentence of the app leaves him in the nominative after one of these words
    const left = (say: (en: string) => string) => Object.keys(AR).filter((en) => /\{\d\}/.test(en) && /(?:^|[\s(«])(?:ب?رواية|لـ|عن|مع|عند) ?أبو /.test(say(en)));
    assert.deepEqual(left((en) => t(en, name, name, name, name)), []);
    assert.ok(left((en) => AR[en].replace(/\{\d\}/g, name)).includes("Read with {0}"), "broken: the name put in as it is");
  } finally { useLang("en"); }
});

// ---- what a module says in English alone, said again by i18n.ts so that it can be said in Arabic --------------------

const VERSES: Shahid[] = [{ poem: "shatibiyyah", verses: [111, 112, 183], agrees: null }, { poem: "durrah", verses: [7], agrees: null },
  ...Object.values(THREE).map((x): Shahid => ({ poem: "shatibiyyah", verses: [359], agrees: x.as }))];
const PLACES: [WordPlace, string | undefined][] = [
  [{ surah: 2, ayah: 14, word: 9, hafs: "2:14" }, "al-Kūfī"], [{ surah: 2, ayah: 13, word: 9, hafs: "2:14" }, "al-Madanī al-akhīr"],
  [{ surah: 2, ayah: 13, word: null, hafs: "2:14" }, undefined], [{ surah: 2, ayah: null, word: null, hafs: "2:14" }, "x"],
];
const OUTCOMES = [{ error: new Error("disk full") }, ...(["current", "offline", "retired", "failed"] as const).map((status) => ({ status, message: "HTTP 500" })),
  { status: "ok", message: "updated: 3 files downloaded (280 files in all)" }] as (SyncOutcome | { error: unknown })[];
const INDEXES = [{ schema: 6 }, { schema: 6, build: { commit: "abc", dirty: true, date: "2026-12-25" } }, { schema: 6, build: { commit: "abc", dirty: false, date: "2026-12-25" } }] as Parameters<typeof versionLine>[0][];

/** The notices of a link to a reading beside the twenty, each with its sentence: among the others once that is in src/ar.ts. */
const TRIAL_NOTICES: [notice: string, key: string][] = (["off", "failed"] as const).map((why) => [unknownRawiNotice("hafs-tayyibah", (id) => id === "hafs", "حفص", why)!,
  why === "off" ? "The link is to an experimental reading, which Settings turns on. Showing {0} instead." : "The experimental reading did not load. Check the connection. Showing {0} instead."]);
/** Every such sentence, as its module says it. */
const theirs = (): string[] => [
  ...VERSES.map(shahidLine), ...PLACES.map(([p, c]) => placeLine(p, c)),
  ...[...KEY_SIGNS, ...KEY_SQUARES].map((k) => k.how), ...OUTCOMES.map(syncLine), ...INDEXES.map(versionLine),
  unknownRawiNotice("zz", () => false, "ورش")!, ...TRIAL_NOTICES.filter(([, key]) => Object.hasOwn(AR, key)).map(([notice]) => notice), "the stored state is unreadable (bad JSON); the stored readings are not used",
  placeOf({ slot: "2:14:1" }), placeOf({ slot: "2:14:1", verse: 13 }),
];
const differ = (xs: readonly string[], again: (s: string) => string) => xs.filter((x) => again(x) !== x);
/** Arabic text with what is left in Latin letters, but data kept apart (`iso`) and markup: a sentence `said` does not know. */
const latin = (xs: readonly string[]) => xs.filter((x) => /\p{Script=Latin}|\d/u.test(x.replace(/\u2068[^\u2069]*\u2069|<[^>]*>|&\w+;/g, "").replace(/\bv(?=[٠-٩])/g, "")));

test("in English, `said` changes no word of what the modules say", () => {
  assert.deepEqual(differ([...theirs(), ...TRIAL_NOTICES.map(([notice]) => notice)], said), []);
  assert.deepEqual(TRIAL_NOTICES.map(([notice]) => notice.includes("experimental reading")), [true, true]);
  assert.equal(differ(["a sentence"], (s) => `${s}, changed`).length, 1);
  assert.equal(said("A sentence no module says."), "A sentence no module says.");
  assert.equal(saidCites(citeLine(["wafi 75", "budur 30", "as_hafs"])), "al-Wāfī 75 · al-Budūr al-Zāhirah 30 · as Ḥafṣ");
});

test("in Arabic, nothing of them is left in English but what is data's", () => {
  useLang("ar");
  try {
    assert.deepEqual(latin([...theirs().map(said), saidCites(citeLine(["wafi 75", "as_hafs"]))]), []);
    assert.deepEqual(latin(["A sentence no module says.", "صفحة 4"].map(said)), ["A sentence no module says.", "صفحة 4"]);
    assert.equal(latin([`صفحة ${t("A sentence with no Arabic")}`]).length, 1);
  } finally { useLang("en"); }
});

test("a rāwī's full name in Arabic is his name ʿan his qāriʾ, once", () => {
  const root = new URL("../../", import.meta.url), read = (p: string) => readFileSync(new URL(p, root), "utf8");
  const ruwat = buildRuwat(read("mushaf_core/ruwat.py"), read("data/readers.yaml"));
  /** Full names that are not "rāwī عن qāriʾ" in Arabic letters, or name the qāriʾ twice. */
  const odd = (names: readonly string[]) => names.filter((n) => n.split(" عن ").length !== 2 || /\p{Script=Latin}/u.test(n));
  assert.deepEqual(ruwat.map(saidFull), ruwat.map((r) => r.full));
  assert.deepEqual(ruwat.map((r) => saidQari(r.qari, r.qariEn)), ruwat.map((r) => r.qariEn));
  useLang("ar");
  try {
    assert.deepEqual(odd(ruwat.map(saidFull)), []);
    assert.deepEqual(odd(["ورش", "الدوري عن أبي عمرو عن أبي عمرو", "ورش عن Nāfiʿ"]), ["ورش", "الدوري عن أبي عمرو عن أبي عمرو", "ورش عن Nāfiʿ"]);
  } finally { useLang("en"); }
});

// ---- the names the data has in English alone (src/ar_terms.ts) ----------------------------------------------------------

/** What the published data names in English alone: options, a word's end at a stop, the counts. */
function published(index: DataIndex): Set<string> {
  const out = new Set<string>();
  // (the options of the default layout: al-Kisāʾī's two of hāʾ al-taʾnīth, on a page of the 16-line print alone, have no Arabic)
  for (const { file } of Object.values(index.layouts.madinah15.options))
    for (const k of publishedFile<SlimCatalogue>(file).keys) for (const s of [k.label, k.sublabel]) if (s) out.add(s);
  // (the books' names are src/books.ts's, test/books.test.ts)
  for (const { stop } of index.parts) {
    const { ends, why } = publishedFile<StopFile>(stop.file).names;
    for (const e of Object.values(ends ?? {})) out.add(e.en);
    for (const w of Object.values(why ?? {})) out.add(w);
  }
  for (const a of Object.values<{ name: string }>(JSON.parse(readFileSync(new URL("../public/site.json", import.meta.url), "utf8")).ayat)) out.add(a.name);
  return out;
}
const unnamed = (names: Iterable<string>, terms: Readonly<Record<string, string>>) => [...names].filter((n) => !Object.hasOwn(terms, n));
const index = publishedIndex();

test("every name the published data has in English alone has its Arabic, and none is left over", { skip: !index && "nothing published (npm run assets)" }, () => {
  const names = published(index!);
  assert.ok(names.size > 140, `${names.size} names`);
  assert.deepEqual(unnamed(names, TERMS), []);
  assert.deepEqual(Object.keys(TERMS).filter((k) => !names.has(k)), []);
  // broken input: an option the table does not know, and one gone from the data
  assert.deepEqual(unnamed([...names, "a new option"], TERMS), ["a new option"]);
  assert.deepEqual(unnamed(names, Object.fromEntries(Object.entries(TERMS).filter(([k]) => k !== "madd al-badal"))), ["madd al-badal"]);
});

test("a name of the data in the interface's language: English as it is, Arabic by the table, else kept apart", () => {
  assert.equal(term("madd al-badal"), "madd al-badal");
  useLang("ar");
  try {
    assert.equal(term("madd al-badal"), TERMS["madd al-badal"]);
    assert.equal(term("constructor"), "\u2068constructor\u2069");
    assert.equal(saidCites("wafi 75, 80 · budur 30-31"), `${BOOKS.wafi.ar} ٧٥، ٨٠ · ${BOOKS.budur.ar} ٣٠–٣١`);
    assert.equal(saidCites("another 5"), "\u2068another 5\u2069");
  } finally { useLang("en"); }
  for (const [en, ar] of Object.entries(TERMS)) assert.ok(/[\u0621-\u064a]/.test(ar) && !/\p{Script=Latin}/u.test(ar), en);
});
