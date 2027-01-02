/** The landing page and the page about the muṣḥaf (web/landing.html, web/about.html, scripts/landing.ts, scripts/landing_html.ts):
 *  what they say of the pictures and of the data is what they are, the only figures are the layouts' pages, on the page about it,
 *  and the only book text is verses of data/matn/. What a press does (the words marked, the reader kept), the page colour, and
 *  the ways in and about on a page are held here too. The
 *  pictures are drawn here from the published readings (web/public/, `npm run assets`); none need be on disk. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { decodePng, encodePng } from "../scripts/icons.ts";
import { keysOf, OG_SIZE, ogPixels, polygons } from "../scripts/og.ts";
import { CUT_FOR } from "../scripts/og_name.ts";
import { catalogueOf, packOf, site } from "../scripts/drawn.ts";
import { NOT_READ, pairFaults, pairId, pairsOf, pictures, SHOWN, type Manifest } from "../scripts/landing.ts";
import { arabicPage, fillLanding, landingBooks, themeScript, values, verse } from "../scripts/landing_html.ts";
import { scriptHashes, securityHeaders } from "../scripts/site_files.ts";
import { PAGE_MARKS, readColour, THEME_COLOR, themeOf } from "../src/theme.ts";
import { WORKS } from "../src/books.ts";
import { creditsHtml } from "../src/credits.ts";
import { LANDING_AR } from "../scripts/landing_ar.ts";
import { REPO } from "../scripts/node.ts";
import { pageChoice, Refused, resolve } from "../src/pack.ts";
import { arDigits, saidFull, useLang } from "../src/i18n.ts";
import { changed, PICKED, shownAs, start, step, type WordShare } from "../src/landing.ts";
import { kept } from "../src/site_lang.ts";
import { NAME, NAME_AR, SITE } from "../src/name.ts";

const template = readFileSync(join(REPO, "web/landing.html"), "utf8"), aboutTemplate = readFileSync(join(REPO, "web/about.html"), "utf8");
const status = readFileSync(join(REPO, "STATUS.md"), "utf8");
const { files, manifest } = await pictures();
const html = fillLanding(template, values(manifest)), about = fillLanding(aboutTemplate, values(manifest));
const met = new Set<string>(), ar = fillLanding(arabicPage(template, met), values(manifest, "ar"), "ar"), aboutAr = fillLanding(arabicPage(aboutTemplate, met), values(manifest, "ar"), "ar");
const privacyTemplate = readFileSync(join(REPO, "web/privacy.html"), "utf8");
const privacy = fillLanding(privacyTemplate, values(manifest)), privacyAr = fillLanding(arabicPage(privacyTemplate, met), values(manifest, "ar"), "ar");
const ruwat = site().ruwat;

/** `html` with `from` changed to `to`: a broken input, which must differ. */
const broken = (from: string | RegExp, to: string, of = html) => {
  const out = of.replace(from, to);
  assert.notEqual(out, of, `nothing to break at ${from}`);
  return out;
};

function fileFaults(m: Manifest, have: ReadonlyMap<string, string | Buffer>): string[] {
  const out: string[] = [];
  for (const r of ruwat) {
    const p = m.fatihah[r.id];
    if (!p || !have.has(p.src.slice("/landing/".length))) out.push(`${r.id} has no file`);
  }
  for (const [name, svg] of have) if (name.split(".")[1] !== createHash("sha256").update(svg).digest("hex").slice(0, 16)) out.push(`${name} is not named by its content`);
  return out;
}

test("every rāwī has a picture, named by its content", () => {
  assert.equal(ruwat.length, 20);
  assert.deepEqual(fileFaults(manifest, files), []);
  const { warsh: _w, ...less } = manifest.fatihah;
  assert.deepEqual(fileFaults({ ...manifest, fatihah: less }, files), ["warsh has no file"]);
  const [name, svg] = [...files][0];
  assert.ok(fileFaults(manifest, new Map([...files, [name, `${svg} `]])).includes(`${name} is not named by its content`));
});

/** Each rāwī's button: one, with his name, and his picture and sentence as computed. */
function keyFaults(page: string): string[] {
  return ruwat.flatMap((r) => {
    const got = [...page.matchAll(new RegExp(`<button [^>]*data-rawi="${r.id}"[^>]*>`, "g"))].map((m) => m[0]);
    if (got.length !== 1) return [`${r.id}: ${got.length} buttons`];
    const attr = (a: string) => got[0].match(new RegExp(` ${a}="([^"]*)"`))?.[1];
    const same = ruwat.filter((o) => o.id !== r.id && files.get(manifest.fatihah[o.id].src.slice(9)) === files.get(manifest.fatihah[r.id].src.slice(9)));
    return [
      ...(attr("aria-label") === r.full ? [] : [`${r.id} is called ${attr("aria-label")}`]),
      ...(attr("data-src") === manifest.fatihah[r.id].src ? [] : [`${r.id} shows ${attr("data-src")}`]),
      ...(same.every((o) => attr("data-same")?.includes(o.label)) && (same.length > 0) === attr("data-same")?.startsWith("The same page for") ? [] : [`${r.id}: ${attr("data-same")}`]),
    ];
  });
}

test("a reader's letter says who shares his page, as they are drawn", () => {
  assert.deepEqual(keyFaults(html), []);
  assert.deepEqual(keyFaults(broken('data-rawi="susi"', 'data-rawi="suri"')), ["susi: 0 buttons"]);
  assert.equal(keyFaults(broken(/data-same="The same page for [^"]*"/, 'data-same="No other reader has this page."')).length, 1);
});

/** The pages of the layouts: a button for each, that says its lines (and the print, where two have as many), and one of them shown. */
function layoutFaults(page: string): string[] {
  const at = page.slice(page.indexOf('id="layouts"')), got = [...at.matchAll(/<button [^>]*data-src="([^"]*)">(\d+) lines(, [\w-]+)?</g)].map((m) => `${m[2]}${m[3] ?? ""}: ${m[1]}`);
  const PRINT: Record<string, string> = { madinah15: ", Madinah", indopak15: ", Indo-Pak" };
  const want = Object.entries(manifest.pages).map(([id, p]) => `${site().layouts.find((l) => l.id === id)!.rows}${PRINT[id] ?? ""}: ${p.src}`);
  return [...want.filter((w) => !got.includes(w)), ...(page.includes(`<img src="${manifest.pages.madinah15.src}"`) ? [] : ["no page shown"])];
}

test("each page layout's button shows a page of as many lines as it says", () => {
  assert.deepEqual(layoutFaults(html), []);
  assert.deepEqual(layoutFaults(broken(">13 lines<", ">14 lines<")), [`13: ${manifest.pages.indopak13.src}`]);
  assert.deepEqual(layoutFaults(broken(">15 lines, Indo-Pak<", ">15 lines, Madinah<")), [`15, Indo-Pak: ${manifest.pages.indopak15.src}`]);
});

/** The share of the letters' outlines of one picture that another has too: none of another font's. */
function shared(a: string, b: string): number {
  const outlines = (src: string) => new Set([...String(files.get(src.slice("/landing/".length))).matchAll(/ d="(M[^"]{40,})"/g)].map((m) => m[1]));
  const [x, y] = [outlines(a), outlines(b)];
  assert.ok(x.size > 20 && y.size > 20, "letters to compare");
  return [...x].filter((d) => y.has(d)).length / x.size;
}
test("the pages of the three Indo-Pak prints are shown in the Indo-Pak script, the Madinah print's in its own", () => {
  const { madinah15, indopak13, indopak16, indopak15 } = manifest.pages, madinah = manifest.fatihah.hafs.src;
  const faults = (m: typeof manifest.pages) => [...["indopak13", "indopak16", "indopak15"].filter((l) => shared(m[l].src, madinah) > 0), ...(shared(m.madinah15.src, madinah) > 0.2 ? [] : ["madinah15"])];
  assert.deepEqual(faults(manifest.pages), []);
  assert.ok(shared(indopak13.src, indopak16.src) > 0.2, "one font for both");
  assert.deepEqual(faults({ madinah15: indopak13, indopak13: madinah15, indopak16, indopak15 }), ["indopak13", "madinah15"], "broken: the scripts changed over");
});

/** The skip link: the first thing Tab reaches, to the page's main content. */
function skipFaults(page: string, said: string): string[] {
  const first = page.slice(page.indexOf("<body")).match(/<(a|button|input|select|textarea)[\s>][^<]*/)?.[0] ?? "";
  const to = first.match(/^<a class="skip" href="#([\w-]+)">/)?.[1];
  return [...(to && first.endsWith(`>${said}`) ? [] : ["no skip link first"]), ...(to && new RegExp(`<main [^>]*id="${to}"`).test(page) ? [] : ["it does not lead to the main content"])];
}
test("the first thing Tab reaches on each page leads to its main content, in both languages", () => {
  for (const page of [html, about, privacy]) assert.deepEqual(skipFaults(page, "Skip to the content"), []);
  for (const page of [ar, aboutAr, privacyAr]) assert.deepEqual(skipFaults(page, LANDING_AR["Skip to the content"]), []);
  assert.deepEqual(skipFaults(broken('<a class="skip" href="#main">Skip to the content</a>', ""), "Skip to the content"), ["no skip link first", "it does not lead to the main content"]);
  assert.deepEqual(skipFaults(broken('<main id="main"', "<main"), "Skip to the content"), ["it does not lead to the main content"]);
});

test("the word pressed is framed in its line", () => {
  const svg = String(files.get(manifest.tap.src.slice("/landing/".length)));
  const frame = svg.match(/<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)" rx="6"/)!.slice(1).map(Number), [, top, w, h] = svg.match(/viewBox="[\d.-]+ ([\d.-]+) ([\d.]+) ([\d.]+)"/)!.map(Number);
  assert.ok(frame[0] > 0 && frame[0] + frame[2] < w && frame[1] > top + h / 4 && frame[1] + frame[3] < top + h * 3 / 4, "in the middle one of three lines");
  assert.ok(html.includes(manifest.tap.src));
});

/** The grid's cells against what the data takes. */
function gridFaults(page: string, refused: readonly string[]): string[] {
  const cells = (a: string) => [...page.matchAll(new RegExp(`data-${a}="([\\w-]+)"`, "g"))].map((m) => m[1]).sort().join(" ");
  return [
    ...(cells("refused") === [...refused].sort().join(" ") ? [] : [`not read on the page: ${cells("refused")}; by the data: ${refused.join(" ")}`]),
    ...(cells("pair") === SHOWN.map(pairId).sort().join(" ") ? [] : [`offered on the page: ${cells("pair")}`]),
  ];
}

test("the two pairs the page calls not read are refused by the data, and the four it shows are taken", async () => {
  const cat = await catalogueOf("warsh");
  assert.deepEqual(pairsOf(cat).refused.sort(), NOT_READ.map(pairId).sort());
  assert.deepEqual(pairFaults(cat), []);
  assert.deepEqual(gridFaults(html, pairsOf(cat).refused), []);
  // the page's own pack says the same
  const pack = await packOf("warsh", 3);
  const read = ([badal, imala_ya]: readonly [string, string]) => () => resolve(pack, pageChoice(pack, { badal, imala_ya }).choice);
  for (const p of NOT_READ) assert.throws(read(p), Refused, pairId(p));
  for (const p of SHOWN) assert.doesNotThrow(read(p), pairId(p));
  // broken: a refused pair offered; data with no rule; a cell of the grid changed
  assert.deepEqual(pairFaults(cat, [...SHOWN, NOT_READ[0]], NOT_READ.slice(1)), [`the page offers ${pairId(NOT_READ[0])}, which the data refuses`]);
  const free = { ...cat, relations: { ...cat.relations!, rows: [] }, constraints: { ...cat.constraints, enforced: [] } };
  assert.equal(pairFaults(free).length, 2);
  assert.equal(gridFaults(broken(`data-refused="${pairId(NOT_READ[0])}"`, `data-pair="${pairId(NOT_READ[0])}"`), pairsOf(cat).refused).length, 2);
});

/** What is wrong with the cells that are not read: each a button that says it is unavailable and holds its reason. */
function refusedFaults(page: string, lang: "en" | "ar" = "en"): string[] {
  return NOT_READ.map(pairId).flatMap((p) => {
    const cell = page.match(new RegExp(`<(\\w+) [^>]*data-refused="${p}"[^>]*>`));
    if (cell?.[1] !== "button") return [`${p} is not a button`];
    const attr = (a: string) => cell[0].match(new RegExp(` ${a}="([^"]*)"`))?.[1], r = manifest.why[lang][p];
    return [...(attr("aria-disabled") === "true" ? [] : [`${p} does not say it is unavailable`]),
      ...(attr("data-who") && attr("data-why") === r.why && attr("data-cites") ? [] : [`${p} has no reason`])];
  });
}

test("a cell that is not read is a button holding the app's reason and its pages, in both languages", () => {
  assert.deepEqual(refusedFaults(html), []);
  assert.deepEqual(refusedFaults(ar, "ar"), []);
  assert.deepEqual(manifest.why.en["tawassut-fath"], { who: "tawassuṭ (madd al-badal)", why: "Not read with fatḥ (imālah and taqlīl).", cites: "al-Ḍabbāʿ, Sharḥ Itḥāf al-Bariyyah 246 · al-Budūr al-Zāhirah 30, 232" });
  assert.deepEqual(refusedFaults(broken(/(data-refused="qasr-taqlil"[^>]*) data-why="[^"]*"/, "$1")), ["qasr-taqlil has no reason"]);
  assert.deepEqual(refusedFaults(broken(/<button (?=[^>]*data-refused="qasr-taqlil")/, "<span ")), ["qasr-taqlil is not a button"]);
});

/** What is wrong with the two readers' line: a picture with nothing shaded, in its own page colour. */
function compareFaults(have: ReadonlyMap<string, string | Buffer>): string[] {
  return (["warsh", "hafs"] as const).flatMap((r) => {
    const day = manifest.compare[r].src, svg = (src: string) => String(have.get(src.slice("/landing/".length)) ?? "");
    return [[day, PAGE_MARKS.day.changed], [manifest.bw[day], PAGE_MARKS.mono.changed]].filter(([src, fill]) => !svg(src).includes(`rx="6" fill="${fill}"`)).map(([, fill]) => `${r}: nothing shaded ${fill}`);
  });
}

test("the two readers' line shades what they read differently, by day and in black and white", () => {
  assert.deepEqual(compareFaults(files), []);
  assert.equal(compareFaults(new Map([...files].map(([n, s]) => [n, String(s).replaceAll('rx="6"', "")]))).length, 4);
});

/** A page's words as read: no head, drawing or tag, and no cite of a poem (its verse numbers are not figures). */
const words = (page: string) => page.replace(/<head>[\s\S]*<\/head>|<svg[\s\S]*?<\/svg>|<!--[\s\S]*?-->/g, " ").replace(/<[^>]*>/g, " ")
  .replace(/al-Shāṭibiyyah [\d–]+(?: and \d+)?/g, " ").replace(/\s+/g, " ");
const figures = (page: string) => (words(page).match(/\d[\d,]*\d/g) ?? []).filter((n) => Number(n.replaceAll(",", "")) >= 100);

/** A page without its bibliography, whose figures are the years the books were printed in. */
const BOOKS_LISTED = /<ul class="works">[\s\S]*?<\/ul>/g;
const unlisted = (page: string) => page.replace(BOOKS_LISTED, " ");
const YEARS = WORKS.flatMap((g) => g.works).flatMap((w) => w.print.en.match(/\d{4}/g) ?? []);

/** What the page about it says in figures: the pages of each layout, as STATUS.md has them, the years of the books, and nothing else
 *  (no count of rulings or of words that agree: the maintainer, 2026-12-27). Of the 13 lines, whose print numbers its pages from 2,
 *  the first and last number too, as site.json has them. */
function figureFaults(whole: string): string[] {
  const page = unlisted(whole), listed = figures((whole.match(BOOKS_LISTED) ?? []).join(" "));
  const read = (re: RegExp) => { const m = status.match(re); assert.ok(m, `STATUS.md: ${re}`); return m[1]; };
  const p15 = read(/Madinah print's (\d+) pages/), p13 = read(/13-line Indo-Pak print's (\d+)/), p16 = read(/16-line one's (\d+)/), p15i = read(/15-line one's (\d+)/);
  // (a print numbered from 2 has one page fewer than its last number, which the reader counts to: the line says both)
  const numbered = (id: string) => { const { first, last } = site().layouts.find((l) => l.id === id)!; return { said: `(numbered ${first} to ${last})`, last: String(last) }; };
  const n13 = numbered("indopak13"), n15 = numbered("indopak15"), n16 = numbered("indopak16");
  const text = words(page), claims = [`15 lines the Madinah print, ${p15} pages`, `15 lines an Indo-Pak print, ${p15i} pages ${n15.said}`, `13 lines an Indo-Pak print, ${p13} pages ${n13.said}`, `16 lines an Indo-Pak print, ${p16} pages ${n16.said}`];
  return [...listed.filter((n) => !YEARS.includes(n)).map((n) => `${n} is no year of a book`), ...claims.filter((c) => !text.includes(c)).map((c) => `not "${c}"`),
    ...figures(page).filter((n) => ![p15, p13, p16, p15i, n13.last, n15.last, n16.last].includes(n)).map((n) => `${n} is none of the layouts' pages`)];
}


/** A picture of a word or a line is named for whose it is and gives no words: they follow it, in Arabic, as do the words
 *  shaded in the two lines. */
function saidFaults(page: string): string[] {
  const said = (words: string) => `<span class="sr" lang="ar" dir="rtl">${words}</span>`;
  const want = [...manifest.cards.flatMap((c) => [[c.warsh.src, c.text], [c.hafs.src, c.his]]), ...(["warsh", "hafs"] as const).map((r) => [manifest.compare[r].src, manifest.said[r].text])];
  const out = want.filter(([src, words]) => !words || !new RegExp(`<img src="${src}"[^>]*>${said(words)}`).test(page)).map(([src]) => `no words after ${src}`);
  return [...out, ...(["warsh", "hafs"] as const).filter((r) => !manifest.said[r].shaded || !page.includes(said(manifest.said[r].shaded))).map((r) => `${r}: the shaded words are not said`)];
}

test("the front page's comparisons say their words", () => {
  for (const page of [html, ar]) assert.deepEqual(saidFaults(page), []);
  assert.notDeepEqual(manifest.said.warsh.shaded, manifest.said.hafs.shaded);
  // broken input: the pictures alone
  assert.equal(saidFaults(html.replaceAll(/<span class="sr" lang="ar" dir="rtl">[^<]*<\/span>/g, "")).length, manifest.cards.length * 2 + 4);
});
test("the only figures on the page about it are the layouts' pages, as STATUS.md has them, and the years of the books", () => {
  assert.deepEqual(figureFaults(about), []);
  assert.equal(figureFaults(broken("numbered 2 to 848", "numbered 1 to 848", about)).length, 1);
  assert.equal(figureFaults(broken("numbered 2 to 848", "numbered 2 to 849", about)).length, 2);
  assert.equal(figureFaults(broken("numbered 2 to 611", "numbered 2 to 610", about)).length, 1);
  assert.equal(figureFaults(broken("numbered 2 to 549", "", about)).length, 1);
  assert.equal(figureFaults(broken("604 pages", "640 pages", about)).length, 2);
  assert.deepEqual(figureFaults(broken("Most come from", "3,320 rulings come from", about)), ["3,320 is none of the layouts' pages"]);
  assert.deepEqual(figureFaults(broken("4th ed.", "3,320 rulings.", about)), ["3,320 is no year of a book"]);
});

/** Links of the site's pages into the files of the repository: those are written for whoever works on it, not for a reader. */
const intoFiles = (page: string) => [...page.matchAll(/href="([^"]*)"/g)].map((m) => m[1]).filter((u) => /github\.com\/[^/]+\/al-mushaf\/(?:blob|raw|tree)\/|\.md(?:#|$)/.test(u));

test("no page of the site sends its reader to a working file of the repository", () => {
  for (const page of [html, about, ar, aboutAr]) assert.deepEqual(intoFiles(page), []);
  const status = "https://github.com/eahmed234/al-mushaf/blob/main/STATUS.md#needs-a-ruling";
  assert.deepEqual(intoFiles(broken('href="https://github.com/eahmed234/al-mushaf"', `href="${status}"`, about)), [status]);
});

test("the bibliography is whole on both pages: each book by its title, a link to the copy read, its author and its print", () => {
  for (const [page, lang] of [[about, "en"], [aboutAr, "ar"]] as const) {
    assert.ok(page.includes(landingBooks(lang)), lang);
    for (const w of WORKS.flatMap((g) => g.works)) assert.ok(landingBooks(lang).includes(`href="https://aljam3.com/${lang}/${w.aljam3}">`), w.title.en);
  }
  // its Arabic is beside each title on the English page, and once on the Arabic one
  assert.equal(about.match(/<span class="ar" lang="ar" dir="rtl">/g)?.length, WORKS.flatMap((g) => g.works).length);
  assert.ok(!aboutAr.includes('class="ar"'));
});

/** What a visitor is shown that names the readings beside the twenty: nothing does while they are an experiment (docs/decisions.md,
 *  Scope). Their row in Settings is hidden until it is asked for, and what is hidden is not shown. (README.md is not to name them either, but
 *  a push of it alone runs nothing, so no test reads it: .github/workflows/ci.yml.) */
const beside = (page: string) => page.replace(/<!--[\s\S]*?-->|<section [^>]*\shidden>[\s\S]*?<\/section>/g, " ").match(/[ṬT]ayyib\p{L}*|kubr\p{L}*|الطي[ّ]?بة|الكبرى/giu) ?? [];

test("nothing public names the readings beside the twenty", () => {
  const app = readFileSync(join(REPO, "web/index.html"), "utf8"), appCss = readFileSync(join(REPO, "web/src/app.css"), "utf8");
  const forms = readdirSync(join(REPO, ".github/ISSUE_TEMPLATE")).map((f) => `.github/ISSUE_TEMPLATE/${f}`);
  for (const [name, page] of [["/", html], ["/about/", about], ["/ar/", ar], ["/ar/about/", aboutAr], ["/privacy/", privacy], ["/ar/privacy/", privacyAr], ["the app", app], ["the app's style", appCss.replace(/\/\*[\s\S]*?\*\//g, "")], ["its credits", creditsHtml(true)],
    ...["CONTRIBUTING.md", ...forms].map((f) => [f, readFileSync(join(REPO, f), "utf8")])]) assert.deepEqual(beside(page), [], name);
  // broken input: the row in Settings left open, and a book of theirs in the bibliography
  assert.ok(beside(broken(/(<section id="experimental"[^>]*) hidden>/, "$1>", app)).length > 0);
  assert.deepEqual(beside(broken("4th ed.", "Itḥāf al-Nufūs al-Ṭayyibah", about)), ["Ṭayyibah"]);
  assert.deepEqual(beside(broken("ط ٤", "شرح طرق الطيبة", aboutAr)), ["الطيبة"]);
});

/** What the landing page leaves to the page about it: figures, the books (but for the two poems) and who made it. */
const elsewhere = (page: string) => [...figures(page), ...(words(page).match(/al-Wāfī|al-Īḍāḥ|al-Budūr|King Fahd|KFGQPC|Eisa|Yusuf|licen[cs]e/g) ?? [])];

test("the landing page is about what the muṣḥaf does: figures, books and names are on the page about it", () => {
  assert.deepEqual(elsewhere(html), []);
  assert.deepEqual(elsewhere(broken("Free, no account", "3,320 rulings from al-Wāfī by Eisa")), ["3,320", "al-Wāfī", "Eisa"]);
  for (const what of ["604", "al-Wāfī", "al-Īḍāḥ", "al-Budūr", "King Fahd", "Eisa", "Yusuf", "licence"]) assert.ok(elsewhere(about).includes(what), what);
  assert.ok(html.includes('href="/about/"') && about.includes('href="/?home"'), "each leads to the other");
});

/** The Arabic in a source of the page: there is to be none, so that no book text is kept in it. */
const arabic = (source: string) => source.match(/\p{Script=Arabic}+/gu) ?? [];

test("the only book text is the cards' verses, read from data/matn/ when the page is built", () => {
  const cited = manifest.cards.map((c) => c.shahid.verses[0]);
  assert.ok(cited.includes(445) && cited.length === 3, String(cited));
  for (const v of cited.map((n) => verse("shatibiyyah", n))) assert.ok(html.includes(v.a) && html.includes(v.b));
  for (const f of ["landing.html", "about.html", "src/landing.ts", "src/landing.css", "scripts/landing.ts", "scripts/drawn.ts", "scripts/landing_html.ts", "privacy.html", "src/site_lang.ts", "scripts/og.ts", "scripts/og_name.ts"]) {
    assert.deepEqual(arabic(readFileSync(join(REPO, "web", f), "utf8")), [], f);
  }
  assert.deepEqual(arabic(broken("{{cards.2.verse.a}}", "وجوه", template)), ["وجوه"]);
  assert.throws(() => verse("shatibiyyah", 99_999), /no verse/);
});

/** What leads nowhere: a link into the page with no such place, a picture or a value left unfilled. */
function deadEnds(page: string): string[] {
  const ids = new Set([...page.matchAll(/ id="([\w-]+)"/g)].map((m) => m[1]));
  return [...[...page.matchAll(/ href="#([\w-]*)"/g)].filter((m) => !ids.has(m[1])).map((m) => `#${m[1]}`),
    ...[...page.matchAll(/ (?:src|href|data-src|data-a|data-b)="(\/landing\/[^"]*)"/g)].filter((m) => !files.has(m[1].slice(9))).map((m) => m[1]),
    ...(page.match(/\{\{[^}]*\}\}/g) ?? [])];
}

test("every link and picture leads somewhere, and the name is the one of src/name.ts", () => {
  for (const [page, name] of [[html, NAME], [about, NAME], [privacy, NAME], [ar, NAME_AR], [aboutAr, NAME_AR], [privacyAr, NAME_AR]]) {
    assert.deepEqual(deadEnds(page), []);
    assert.ok(page.includes('href="/read/"') && page.includes(name));
  }
  assert.deepEqual(deadEnds(broken('href="#top"', 'href="#guide"')), ["#guide"]);
  assert.deepEqual(deadEnds(broken(/data-b="[^"]*"/, 'data-b="/landing/none.svg"')), ["/landing/none.svg"]);
  assert.ok(!template.includes(NAME) && !aboutTemplate.includes(NAME));
  assert.throws(() => fillLanding("{{nothing}}", values(manifest)), /nothing for/);
});

/** What is wrong with the picture a link is shown with: its size, and a colour that is not the red, the white or an edge
 *  between the two. */
function pictureFaults(png: Uint8Array): string[] {
  const p = decodePng(png), red = [0x7d, 0x11, 0x28];
  if (p.width !== OG_SIZE.w || p.height !== OG_SIZE.h) return [`${p.width}x${p.height}`];
  let white = 0, other = 0;
  for (let i = 0; i < p.data.length; i += p.channels) {
    const part = (p.data[i] - red[0]) / (255 - red[0]);
    if (red.some((v, c) => Math.abs(p.data[i + c] - (v + (255 - v) * part)) > 2)) other++;
    else if (part > 0.99) white++;
  }
  const share = white / (p.width * p.height);
  return [...(other ? [`${other} pixels of another colour`] : []), ...(share > 0.05 && share < 0.3 ? [] : [`${Math.round(share * 100)}% white`])];
}

test("a link to the site is shown with the name and the twenty letters, 1200 x 630", () => {
  const png = files.get(manifest.og.src.slice("/landing/".length)) as Buffer;
  assert.deepEqual([manifest.og.w, manifest.og.h], [1200, 630]);
  assert.deepEqual(pictureFaults(png), []);
  const blank = (w: number, h: number, c: number[]) => encodePng({ width: w, height: h, channels: 3, data: Uint8Array.from({ length: w * h * 3 }, (_, i) => c[i % 3]) });
  assert.deepEqual(pictureFaults(blank(1200, 600, [0x7d, 0x11, 0x28])), ["1200x600"]);
  assert.deepEqual(pictureFaults(blank(1200, 630, [0x7d, 0x11, 0x28])), ["0% white"]);
  assert.equal(pictureFaults(blank(1200, 630, [0, 128, 0])).length, 2);
  // every reader's letter is the page's own, and each is painted
  const keys = keysOf(template);
  assert.deepEqual(keys.map((k) => k.rawi).sort(), ruwat.map((r) => r.id).sort());
  assert.deepEqual([keys.filter((k) => !k.round).length, keys.filter((k) => k.round).length], [14, 6]);
  assert.throws(() => keysOf(broken('data-rawi="susi"', 'data-rawy="susi"', template)), /19 readers/);
  assert.throws(() => keysOf(broken('<symbol id="l-ta" ', '<symbol id="l-none" ', template)), /#l-ta is not a symbol/);
  const changed = broken(/(<symbol id="l-ta" [^>]*><path fill="currentColor" d=")[^"]*"/, '$1M0 0H1V1Z"', template);
  assert.ok(Buffer.compare(ogPixels(template).data, ogPixels(changed).data) !== 0, "a letter's outline is in the picture");
  assert.throws(() => polygons("M0 0S1 1 2 2"), /not painted here/);
  assert.equal(CUT_FOR, NAME, "the name's outlines are of the name (scripts/og_name.ts)");
});

/** What is wrong with the tags a link's preview is made from. */
function previewFaults(page: string): string[] {
  const tag = (name: string) => page.match(new RegExp(`<meta (?:property|name)="${name}" content="([^"]*)"`))?.[1];
  const image = tag("og:image") ?? "";
  return [
    ...(image === `${SITE}${manifest.og.src}` && files.has(manifest.og.src.slice("/landing/".length)) ? [] : [`og:image is ${image}`]),
    ...(tag("og:image:width") === "1200" && tag("og:image:height") === "630" ? [] : ["the picture's size is not said"]),
    ...(tag("og:url") === `${SITE}/` && page.includes(`<link rel="canonical" href="${SITE}/">`) ? [] : ["the address is not said"]),
    ...["og:title", "og:description", "twitter:card"].filter((n) => !tag(n)).map((n) => `no ${n}`),
    ...(/<title>[^<]+<\/title>/.test(page) && tag("description") ? [] : ["no title or description"]),
  ];
}

test("the page about the muṣḥaf and the privacy page have a link's preview too, each with its own address", () => {
  const faults = (page: string) => {
    const tag = (name: string) => page.match(new RegExp(`<meta (?:property|name)="${name}" content="([^"]*)"`))?.[1];
    const own = page.match(/<link rel="canonical" href="([^"]*)">/)?.[1];
    return [...["description", "og:title", "og:description", "twitter:card"].filter((n) => !tag(n)).map((n) => `no ${n}`),
      ...(tag("og:url") === own && own?.startsWith(SITE) ? [] : ["the address is not said"]), ...(tag("og:image") === `${SITE}${manifest.og.src}` ? [] : ["no picture"])];
  };
  for (const page of [about, aboutAr, privacy, privacyAr]) assert.deepEqual(faults(page), []);
  assert.deepEqual(faults(about.replace('property="og:url"', 'property="url"')), ["the address is not said"]);
});

test("the page has a title, a description, its address and the picture for a link's preview", () => {
  assert.deepEqual(previewFaults(html), []);
  assert.equal(previewFaults(broken(/(property="og:image" content="[^"]*)\.png/, "$1.svg")).length, 1);
  assert.deepEqual(previewFaults(broken('property="og:title"', 'property="title"')), ["no og:title"]);
  assert.deepEqual(previewFaults(broken('<link rel="canonical"', '<link rel="alternate"')), ["the address is not said"]);
});

/** What of an Arabic page is not in Arabic, or leads to the English: Latin words but for names that are written so, a direction, a link. */
const LATIN = /al-mushaf\.pages\.dev|support@wujuh\.app|Cloudflare|Google|Android|JavaScript|GitHub|DigitalKhatt|Amine Anane|Claude|KFGQPC|QUL|HarfBuzz|Commissioner|Noto Sans Arabic|SIL OFL|MIT|CC BY|English/g;
function arabicFaults(page: string): string[] {
  const read = [words(page), ...[...page.matchAll(/ (?:aria-label|alt|data-same|data-says[-ab]*|data-on|data-off|data-badal|data-imala)="([^"]*)"/g)].map((m) => m[1]),
    ...[...page.matchAll(/<meta (?:name="description"|property="og:(?:title|description|image:alt)") content="([^"]*)"|<title>([^<]*)</g)].map((m) => m[1] ?? m[2])];
  return [
    ...read.flatMap((s) => s.replace(LATIN, " ").match(/[A-Za-zĀ-ſʿʾḀ-ỿ]{2,}/g) ?? []),
    ...(read.join(" ").replace(LATIN, " ").match(/(?<![\d.{])\d+(?![\d.])/g) ?? []).map((n) => `the figure ${n}`),
    ...(page.includes('<html lang="ar" dir="rtl">') ? [] : ["it does not run from the right"]),
    ...[...page.matchAll(/<a (?![^>]*data-lang)[^>]*href="(\/(?!ar\/|read\/)[^"]*(?<!\.txt))"/g)].map((m) => `a way to ${m[1]}`),
    ...(/\bappAddress\b|location\.replace/.test(page) ? ["it sends its visitor on"] : []),
  ];
}

test("the Arabic pages are the same pages in Arabic: every sentence, digit and way; none of the table is left over", () => {
  for (const page of [ar, aboutAr, privacyAr]) assert.deepEqual(arabicFaults(page), []);
  assert.deepEqual(Object.keys(LANDING_AR).filter((k) => !met.has(k) && k !== "The same page for {0}." && k !== "No other reader has this page."), []);
  // the readers by the data's names, and who shares whose page as the English says it
  useLang("ar");
  try { for (const r of ruwat) assert.ok(ar.includes(`aria-label="${saidFull(r as Parameters<typeof saidFull>[0])}" data-rawi="${r.id}"`), r.id); } finally { useLang("en"); }
  const sharing = (page: string, none: string) => [...page.matchAll(/data-same="([^"]*)"/g)].map((m) => (m[1] === none ? 0 : m[1].split(/, | and | و(?=[^ ]+)/).length));
  assert.deepEqual(sharing(ar, LANDING_AR["No other reader has this page."]).map((n) => n > 0), sharing(html, "No other reader has this page.").map((n) => n > 0));
  // the figures are the English page's, in Arabic digits
  assert.deepEqual((words(unlisted(aboutAr)).replace(/الشاطبية [٠-٩–]+(?: و[٠-٩]+)?/g, " ").match(/[٠-٩]{3}/g) ?? []).slice(0, 3), figures(unlisted(about)).slice(0, 3).map(arDigits));
  // broken: a sentence with no Arabic; one left in English; a figure; a way to the English page
  assert.throws(() => arabicPage(broken("Free, no account", "Free, with no account", template)), /no Arabic for "Free, with/);
  assert.deepEqual(arabicFaults(broken(LANDING_AR["See which wujūh go together"], "Choose yours", ar)), ["Choose", "yours"]);
  assert.deepEqual(arabicFaults(broken("٦٠٤", "604", aboutAr)), ["the figure 604"]);
  assert.deepEqual(arabicFaults(broken('class="nm" href="/ar/"', 'class="nm" href="/?home"', aboutAr)), ["a way to /?home"]);
  assert.deepEqual(arabicFaults(broken("</head>", '<script>location.replace("/read/")</script></head>', ar)), ["it sends its visitor on"]);
});

test("each page leads to itself in the other language, says so to a search engine, and a press keeps the language", () => {
  const faults = (pages: readonly string[]) => [["/ar/", "ar", "/"], ["/?home", "en", "/ar/"], ["/ar/about/", "ar", "/about/"], ["/about/", "en", "/ar/about/"], ["/ar/privacy/", "ar", "/privacy/"], ["/privacy/", "en", "/ar/privacy/"]].slice(0, pages.length).flatMap(([to, lang, own], i) => {
    const alt = (l: string) => pages[i].match(new RegExp(`hreflang="${l}" href="${SITE}([^"]*)"`))?.[1];
    return [...(pages[i].includes(` data-lang="${lang}" lang="${lang}" hreflang="${lang}" href="${to}">${lang === "ar" ? "العربية" : "English"}<`) ? [] : [`${own} has no way to ${to}`]),
      ...(pages[i].includes(`<link rel="canonical" href="${SITE}${own}">`) && alt("en") === own.replace("/ar", "") && alt("ar") === `/ar${own.replace("/ar", "")}` ? [] : [`${own} is not said to be one of two`])];
  });
  assert.deepEqual(faults([html, ar, about, aboutAr, privacy, privacyAr]), []);
  assert.deepEqual(faults([html, ar, about, broken('href="/about/">', 'href="/ar/about/">', aboutAr)]), ["/ar/about/ has no way to /about/"]);
  assert.deepEqual([kept({ lang: "ar", to: "/ar/" }, "en", null), kept({ lang: "en", to: "/?home" }, "ar", "ar"), kept({ to: "/read/" }, "ar", null), kept({ to: "/read/" }, "ar", "en"), kept({ to: "/read/" }, "en", null), kept({ to: "/ar/about/" }, "ar", null)],
    ["ar", "en", "ar", null, null, null]);
});

test("the arrow keys move the choice, the other way round in a row that runs right to left", () => {
  assert.deepEqual(["ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp", "Home", "End"].map((k) => step(k, 0, 4)), [1, 3, 1, 3, 0, 3]);
  assert.deepEqual(["ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp"].map((k) => step(k, 0, 20, true)), [19, 1, 1, 19]);
  assert.equal(step("a", 0, 4), null);
});

/** Each group of choices the landing page draws does nothing with no script: its class is one the styles then do not show. */
function noScriptFaults(page: string, css: string): string[] {
  const media = /@media \(scripting:none\)\{([\s\S]*?)\n\}/.exec(css)?.[1] ?? "";
  const hidden = (c: string) => new RegExp(`(^|\\n)\\s*([^{}\\n]*,)?\\.${c}(,[^{}\\n]*)?\\{display:none`).test(media) || new RegExp(`(^|\\n)\\.${c}\\{display:none`).test(css);
  return [...page.matchAll(/<div class="([\w-]+)"[^>]*role="radiogroup"/g)].map((m) => m[1]).filter((c) => !hidden(c)).map((c) => `.${c} is shown with no script`);
}

test("with no script no choice that does nothing is shown, and the way to the app is", () => {
  const css = readFileSync(join(REPO, "web/src/landing.css"), "utf8");
  for (const page of [html, ar]) {
    assert.deepEqual(noScriptFaults(page, css), []);
    assert.match(page, /<a class="cta" href="\/read\/">/);
  }
  assert.deepEqual(noScriptFaults(html, css.replace(".keys,.mx{display:none}", "")), [".keys is shown with no script", ".mx is shown with no script"]);
});

// --- a press ----------------------------------------------------------------------------------------------------------

/** A stand-in for an element: what src/landing.ts asks of one. */
function element(attrs: Record<string, string> = {}, children: object[] = []) {
  const on: Record<string, () => void> = {};
  return {
    on, children, textContent: "", tabIndex: 0, previousElementSibling: null, alt: "",
    dataset: Object.fromEntries(Object.entries(attrs).filter(([k]) => k.startsWith("data-")).map(([k, v]) => [k.slice(5), v])),
    getAttribute: (k: string) => attrs[k] ?? null,
    setAttribute: (k: string, v: string) => { attrs[k] = v; },
    toggleAttribute: () => {},
    addEventListener: (type: string, f: () => void) => { on[type] = f; },
    querySelectorAll: () => children,
    focus: () => {},
  };
}
/** What is wrong with what `begin` keeps: nothing as the page is taken up, the pressed reader at a press, and nothing else. */
function keptFaults(begin: typeof start): string[] {
  const reader = (id: string, checked: boolean) => element({ "aria-checked": String(checked), "data-rawi": id, "data-src": `/x/${id}.svg`, "aria-label": id, "data-same": "" });
  const buttons = [reader("warsh", true), reader("qalun", false)];
  const elements: Record<string, ReturnType<typeof element>> = { readers: element({ "data-says": "{0}" }, buttons), pairs: element(), layouts: element(), taps: element(), cards: element() };
  const doc = { documentElement: { classList: { add: () => {} }, dir: "ltr" }, getElementById: (id: string) => (elements[id] ??= element({ src: "/x/warsh.svg" })) };
  const held = new Map<string, string>(), had = (globalThis as { Image?: unknown }).Image;
  (globalThis as { Image?: unknown }).Image = class { src = ""; decode = () => Promise.resolve(); };
  try {
    begin(doc as unknown as Document, () => ({ setItem: (k: string, v: string) => { held.set(k, v); } }));
    const atLoad = held.size;
    buttons[1].on.click?.();
    const pressed = [...held].join(" ");
    return [...(atLoad ? ["kept before any press"] : []), ...(pressed === `${PICKED},qalun` ? [] : [`kept after a press: ${pressed || "nothing"}`])];
  } finally { (globalThis as { Image?: unknown }).Image = had; }
}

test("the reader pressed is kept for the muṣḥaf to propose, and does not make a visitor one who has been here", () => {
  assert.equal(PICKED, "al-mushaf:picked:v1");
  assert.deepEqual(keptFaults(start), []);
  assert.deepEqual(keptFaults((d, s) => { s().setItem(PICKED, "warsh"); start(d, s); }), ["kept before any press"], "broken input: kept on load");
  assert.deepEqual(keptFaults(() => {}), ["kept after a press: nothing"], "broken input: a page that takes nothing up");
  // a store that refuses is let be
  assert.doesNotThrow(() => keptFaults((d) => start(d, () => { throw new Error("SecurityError"); })));
  // / sends on whoever has a stored place (web/landing.html's first script); the pressed reader is none
  const first = template.match(/<script>\n([\s\S]*?)<\/script>/)![1];
  const sentOn = (code: string) => {
    let to: string | null = null;
    new Function("location", "localStorage", "navigator", "matchMedia", "performance", "document", code)(
      { search: "", hash: "", replace: (u: string) => { to = u; } }, { getItem: (k: string) => (k === PICKED ? "warsh" : null) }, { languages: ["en"] },
      () => ({ matches: false }), { getEntriesByType: () => [] }, { documentElement: {} });
    return to;
  };
  assert.equal(sentOn(first), null);
  assert.equal(sentOn(first.replace("al-mushaf:reader:v1", PICKED)), "/read/", "broken input: taken for the stored place");
});

/** What is wrong with what a press on a cell that is not read does, as `begin` takes the page up. */
function reasonFaults(begin: typeof start): string[] {
  const chosen = element({ "aria-checked": "true" }), no = element({ "aria-checked": "false", "aria-disabled": "true", "data-who": "W", "data-why": "Y", "data-cites": "C" });
  Object.assign(no, { removeAttribute: () => {} });
  let shown = "";
  const box = { id: "why", ownerDocument: { createElement: () => ({ textContent: "" }) }, replaceChildren: (...c: (string | { textContent: string })[]) => { shown = c.map((x) => (typeof x === "string" ? x : x.textContent)).join("|"); } };
  const elements: Record<string, object> = { readers: element({}, [element({ "aria-checked": "true" })]), pairs: element({}, [chosen, no]), layouts: element(), taps: element(), cards: element(), why: box };
  const doc = { documentElement: { classList: { add: () => {} }, dir: "ltr" }, getElementById: (id: string) => (elements[id] ??= element({ src: "/x/a.svg" })) };
  begin(doc as unknown as Document, () => ({ setItem: () => {} }));
  const said = () => shown, first = (no.on.click?.(), said()), again = (no.on.click?.(), said());
  return [...(first === "W|Y|C" ? [] : [`pressed: ${first || "nothing"}`]), ...(again === "" ? [] : [`pressed again: ${again}`]),
    ...(no.getAttribute("aria-checked") === "false" ? [] : ["it was chosen"])];
}

test("a cell that is not read says why when pressed, is put away when pressed again, and is never chosen", () => {
  assert.deepEqual(reasonFaults(start), []);
  assert.deepEqual(reasonFaults(() => {}), ["pressed: nothing"], "broken input: a page that takes nothing up");
});

/** What is wrong with the words' boxes: a picture of the page with none, a box that leaves its picture, two readers of one
 *  picture with a word changed between them. */
function boxFaults(words: Record<string, WordShare[]>, m: Manifest = manifest): string[] {
  const srcs = [...new Set([...Object.values(m.fatihah).map((p) => p.src), ...Object.values(m.pairs).flatMap((p) => [p.a.src, p.b.src])])];
  return [
    ...srcs.filter((src) => !words[src]?.length).map((src) => `no words: ${src}`),
    ...Object.values(words).flat().filter(([, x, y, w, h]) => !(x >= 0 && y >= 0 && w > 0 && h > 0 && x + w <= 1.0000001 && y + h <= 1.0000001)).map(([slot]) => `${slot} leaves its picture`),
    ...ruwat.flatMap((r) => ruwat.filter((o) => m.fatihah[o.id].src === m.fatihah[r.id].src).flatMap((o) => changed(words[m.fatihah[r.id].src], words[m.fatihah[o.id].src]).map(([slot]) => `${r.id} to ${o.id}: ${slot}`))),
  ];
}

test("a press marks the words now read otherwise: each picture has its words' boxes, within it", () => {
  assert.deepEqual(boxFaults(manifest.words), []);
  const of = (r: string) => manifest.words[manifest.fatihah[r].src];
  // Warsh's and Ḥafṣ's al-Fātiḥah differ in the one word of 1:4, and readers of one picture in none
  assert.deepEqual(changed(of("warsh"), of("hafs")).map((w) => w[0]), ["1:4:1"]);
  assert.deepEqual(changed(of("warsh"), of("qalun")), []);
  assert.deepEqual(changed(undefined, of("warsh")), []);
  // on the two lines, another way changes the words it is a way of
  const line = (pair: string, l: "a" | "b") => manifest.words[manifest.pairs[pair][l].src];
  assert.deepEqual(changed(line("qasr-fath", "a"), line("tul-taqlil", "a")).map((w) => w[0]), ["2:8:5", "2:8:8"]);
  assert.deepEqual(changed(line("qasr-fath", "b"), line("tul-taqlil", "b")).map((w) => w[0]), ["2:16:5"]);
  // the page holds them
  assert.deepEqual(JSON.parse(html.match(/<script type="application\/json" id="words">([\s\S]*?)<\/script>/)![1]), manifest.words);
  // broken: a box off its picture; a picture left out
  const src = manifest.fatihah.warsh.src, [first, ...rest] = manifest.words[src];
  assert.deepEqual(boxFaults({ ...manifest.words, [src]: [[first[0], 0.99, first[2], first[3], first[4], first[5]], ...rest] }), [`${first[0]} leaves its picture`]);
  const { [src]: _gone, ...less } = manifest.words;
  assert.ok(boxFaults(less).includes(`no words: ${src}`));
});

/** What is wrong with the word figure: each card's button by its word's name, one of them on, its lines the picture shown. */
function tapFaults(page: string, names: readonly string[]): string[] {
  const buttons = [...page.matchAll(/<button [^>]*aria-checked="(\w+)" aria-label="([^"]*)" data-word="(\d)" data-src="([^"]*)"[^>]*>/g)];
  const on = buttons.filter((b) => b[1] === "true"), shown = page.match(/<img src="([^"]*)"[^>]* id="tapped"/)?.[1];
  const open = [...page.matchAll(/<div class="card"( data-off)?>/g)].map((m) => !m[1]);
  return [
    ...(buttons.map((b) => b[2]).join("; ") === names.join("; ") ? [] : [`the words are ${buttons.map((b) => b[2]).join("; ")}`]),
    ...(on.length === 1 && on[0][4] === shown ? [] : ["the word in hand is not the one shown"]),
    ...(on.length === 1 && open.join() === buttons.map((b) => b === on[0]).join() ? [] : ["another card is open"]),
  ];
}

test("each marked word of the three lines has its button and its card, by the rāwī's verse number", () => {
  // (each is named by the word itself, as the data has it, then its āyah and the reader: two words of one āyah differ)
  const names = manifest.cards.map((c) => `${c.text} · Al-Baqarah ${c.ayah} · Warsh ʿan Nāfiʿ`);
  assert.deepEqual(manifest.cards.map((c) => [c.slot, c.ayah]), [["2:8:8", 7], ["2:8:11", 7], ["2:9:6", 8]]);
  assert.equal(new Set(names).size, names.length, "no two words have one name");
  assert.deepEqual(tapFaults(html, names), []);
  assert.equal(tapFaults(html, names.map((n) => n.slice(n.indexOf("Al-Baqarah")))).length, 1, "broken input: the names without their words");
  for (const c of manifest.cards) {
    for (const p of [c.warsh, c.hafs, c.tap]) assert.ok(files.has(p.src.slice("/landing/".length)), p.src);
    const [x, y, w, h] = c.box;
    assert.ok(x >= 0 && y >= 0 && w > 0 && h > 0 && x + w <= 1.0000001 && y + h <= 1.0000001, c.slot);
  }
  assert.ok(ar.includes("<figcaption>الشاطبية ٤٤٥</figcaption>") && ar.includes("<figcaption>الشاطبية ٢١٤</figcaption>"), "the cites, as the app says them");
  assert.equal(tapFaults(broken('<div class="card" data-off>', '<div class="card">'), names).length, 1, "broken input: two cards open");
  assert.equal(tapFaults(broken(/(<img src=")[^"]*("[^>]* id="tapped")/, "$1/landing/none.svg$2"), names).length, 1);
});

// --- the ways in, the narrow page, and the colour -------------------------------------------------------------------------

/** What is wrong with the ways in the opening and its bar: one way into the muṣḥaf, and a way to the page about it. */
function wayFaults(page: string): string[] {
  const opening = page.match(/<header class="hero">[\s\S]*?<\/header>/)?.[0] ?? "", bar = opening.match(/<nav [\s\S]*?<\/nav>/)?.[0] ?? "";
  const ways = opening.match(/href="\/read\/"/g)?.length ?? 0;
  const css = readFileSync(join(REPO, "web/src/landing.css"), "utf8");
  return [...(ways === 1 && !bar.includes('href="/read/"') ? [] : [`${ways} ways into the muṣḥaf in the opening`]),
    ...(/href="(\/ar)?\/about\/"/.test(bar) && !/about-link[^{]*\{display:none/.test(css) ? [] : ["no way to the page about it in the bar"])];
}

test("the opening has one way in, and its bar the way to the page about it, at every width", () => {
  assert.deepEqual(wayFaults(html), []);
  assert.deepEqual(wayFaults(ar), []);
  assert.deepEqual(wayFaults(broken("</nav>", '<a class="cta small" href="/read/">x</a></nav>')), ["2 ways into the muṣḥaf in the opening"]);
  assert.deepEqual(wayFaults(broken('href="/about/">About</a>', 'href="/x/">About</a>')), ["no way to the page about it in the bar"]);
});

/** What could make the choice of layouts wider than a window of 320 px: a width set in px, or two columns as wide as their
 *  words where the window is narrow. */
function widthFaults(css: string): string[] {
  const narrow = /@media \(max-width:360px\)\{([\s\S]*?)\n\}/.exec(css)?.[1] ?? "";
  const wide = [...css.matchAll(/([^{}]*\.pick[^{}]*)\{([^{}]*)\}/g)].flatMap((m) => [...m[2].matchAll(/(?<![\w-])(?:min-)?width:(\d+)px/g)].filter((w) => Number(w[1]) > 288).map((w) => `${w[1]}px`));
  return [...wide, ...(/\.js \.pick\{grid-template-columns:repeat\(2,minmax\(0,1fr\)\)/.test(narrow) ? [] : ["two columns as wide as their words"])];
}

test("the choice of layouts fits a window of 320 px", () => {
  const css = readFileSync(join(REPO, "web/src/landing.css"), "utf8");
  assert.deepEqual(widthFaults(css), []);
  assert.deepEqual(widthFaults(css.replace(".js .pick{display:grid", ".pick{min-width:340px}.js .pick{display:grid")), ["340px"]);
  assert.deepEqual(widthFaults(css.replace(".js .pick{grid-template-columns:repeat(2,minmax(0,1fr));width:100%}", "")), ["two columns as wide as their words"]);
});

/** The rules of the style's blocks of width and height that hold in a window of `w` by `h`. */
function appliesAt(css: string, w: number, h: number): string {
  const holds = (query: string) => [...query.matchAll(/\((min|max)-(width|height):(\d+)px\)/g)].every(([, end, side, n]) => (end === "min" ? 1 : -1) * ((side === "width" ? w : h) - Number(n)) >= 0);
  return [...css.matchAll(/@media ((?:\((?:min|max)-(?:width|height):\d+px\)|,| and )+)\{((?:[^{}]|\{[^{}]*\})*)\}/g)]
    .filter((m) => m[1].split(",").some(holds)).map((m) => m[2]).join("\n");
}
/** What is wrong with the opening on a window wide enough for two columns: too short to hold it, the page stays beside the
 *  letters, no taller than the window, the imams in as many columns as there is room for; tall enough, it is as it was. */
function shortFaults(css: string): string[] {
  const held = (at: string) => /\.hg\{display:contents\}/.test(at) && /\.stick\{[^}]*position:sticky;[^}]*align-self:start/.test(at);
  const fits = (at: string) => /\.paper\{width:min\([^}]*100vh/.test(at) && /\.keys\{grid-template-columns:repeat\(auto-fill,/.test(at) && /\.key\{white-space:nowrap\}/.test(at);
  const short = [[901, 500], [1024, 600], [1024, 700], [1100, 640], [1180, 720], [1239, 859], [1240, 699], [1280, 600], [1366, 650]];
  const other = [[1024, 499], [1024, 860], [1239, 900], [1240, 700], [1280, 499], [1440, 900], [1920, 1080]];
  return [...short.filter(([w, h]) => { const at = appliesAt(css, w, h); return !held(at) || !fits(at); }).map(([w, h]) => `${w}x${h}: the page is not held beside the letters`),
    ...other.filter(([w, h]) => held(appliesAt(css, w, h))).map(([w, h]) => `${w}x${h}: drawn as a short window`)];
}

test("on a wide and short window the opening's page stays in view beside the letters", () => {
  const css = readFileSync(join(REPO, "web/src/landing.css"), "utf8");
  assert.deepEqual(shortFaults(css), []);
  assert.equal(shortFaults(broken("position:sticky;top:12px;", "", css)).length, 9, "broken input: the page left to scroll away");
  assert.deepEqual(shortFaults(broken(/\(max-height:859px\)/, "(max-height:759px)", css)), ["1239x859: the page is not held beside the letters"]);
  assert.ok(shortFaults(broken(/\(min-height:500px\) and \(max-height:859px\)/, "(max-height:859px)", css)).includes("1024x499: drawn as a short window"));
});

test("from 1,240 px the opening's Arabic heading is set smaller, so that the letters stay in sight under it", () => {
  const css = readFileSync(join(REPO, "web/src/landing.css"), "utf8");
  const smaller = (of: string, w: number) => /:root\[lang=ar\] \.hero h1\{font-size:clamp\(54px,min\(4\.2vw,7\.5vh\),72px\)\}/.test(appliesAt(of, w, 700));
  assert.deepEqual([smaller(css, 1240), smaller(css, 1920), smaller(css, 1239)], [true, true, false]);
  assert.equal(smaller(broken(":root[lang=ar] .hero h1{", ":root[lang=ar] .hero h9{", css), 1240), false, "broken input: the heading as the Latin's");
});

/** What leaves the other language's name, a short word, under 44 px to press. */
const nameFaults = (page: string, css: string) => (/<a class="o" data-lang="/.test(page) && /\nnav \.o\[data-lang\]\{[^}]*min-width:44px/.test(css) ? [] : ["the other language's name may be under 44 px wide"]);

test("the other language's name in the bar is 44 px to press at least", () => {
  const css = readFileSync(join(REPO, "web/src/landing.css"), "utf8");
  for (const page of [html, about, privacy]) assert.deepEqual(nameFaults(page, css), []);
  assert.equal(nameFaults(html, broken("min-width:44px;justify-content:center", "justify-content:center", css)).length, 1);
});

/** The two halves of what was one sentence: under the opening's button, and in the closing band. */
const halves = (page: string) => [page.match(/<section class="sec last"[\s\S]*?<p>([^<]*)<\/p>/)?.[1], page.match(/<p class="free">([^<]*)<\/p>/)?.[1]].join(" ");

test("what the muṣḥaf costs stands under the opening's button, each half in its approved words", () => {
  const en = "You can also put two readers side by side. Free, no account, and it works offline.";
  const both = "ويمكنك أن تقارن بين روايتين جنبًا إلى جنب. وهو مجاني، بلا حساب، ويعمل بلا اتصال.";
  assert.equal(halves(html), en);
  assert.equal(halves(ar), both);
  assert.match(html, /href="\/read\/">Open the muṣḥaf<\/a>\s*<p class="free">/);
  assert.notEqual(halves(broken(", and it works offline", "")), en);
  assert.notEqual(halves(broken(LANDING_AR["Free, no account, and it works offline."], "x", ar)), both);
});

/** What is wrong with the page's colour: its first paint as the app's (src/theme.ts) for what is stored and what the device
 *  says, the browser's bars the ground at the top of the page, and the script allowed to run. */
function colourFaults(page: string, bars: Record<"day" | "night" | "mono", string>): string[] {
  const code = [...page.matchAll(/<script>\n([\s\S]*?)<\/script>/g)].map((m) => m[1]).find((c) => c.includes("data-theme"));
  if (!code) return ["no script for the page colour"];
  const out: string[] = [];
  if (page.indexOf(code) > page.indexOf('<link rel="stylesheet"')) out.push("painted before it");
  if (!securityHeaders(scriptHashes(page)).includes(createHash("sha256").update(`\n${code}`).digest("base64"))) out.push("not allowed to run");
  for (const colour of [null, "paper", "night", "mono", "auto"]) for (const dark of [false, true]) {
    const attrs: Record<string, string> = {}, meta = { content: bars.day };
    const doc = { documentElement: { setAttribute: (k: string, v: string) => { attrs[k] = v; }, getAttribute: (k: string) => attrs[k] ?? null, removeAttribute: (k: string) => { delete attrs[k]; } },
      querySelector: () => ({ getAttribute: () => meta.content, setAttribute: (_: string, v: string) => { meta.content = v; } }) };
    new Function("localStorage", "matchMedia", "document", "window", code)({ getItem: () => colour && JSON.stringify({ colour }) }, (q: string) => ({ matches: dark && q === "(prefers-color-scheme: dark)", addEventListener: () => {} }), doc, { addEventListener: () => {} });
    const want = themeOf(readColour(colour === null ? null : { colour }), dark), got = attrs["data-theme"] ?? "day";
    if (got !== want || meta.content.toUpperCase() !== bars[want].toUpperCase()) out.push(`${colour}, dark ${dark}: ${got} ${meta.content}`);
  }
  return out;
}

test("the front page, about and privacy take the page colour chosen in the app, before anything is painted", () => {
  // (the opening's ground, --opening: deep by day and by night, black where there is no colour)
  const madder = { day: "#7d1128", night: "#7d1128", mono: "#000000" };
  for (const page of [html, ar]) assert.deepEqual(colourFaults(page, madder), []);
  for (const page of [about, aboutAr, privacy, privacyAr]) assert.deepEqual(colourFaults(page, THEME_COLOR), []);
  assert.deepEqual(colourFaults(broken(themeScript(true), ""), madder), ["no script for the page colour"]);
  assert.ok(colourFaults(broken('over = {"night"', 'over = {"nigh"'), madder).length > 0, "broken input: white bars over the opening");
  assert.throws(() => themeScript(false, "<script>\n</script>"), /does not set the page colour/);
});

/** The parts of the page about it: a link to each of its headings, in the headings' own words. */
function partFaults(page: string): string[] {
  const headings = [...page.matchAll(/<h2 class="disp" id="([\w-]+)">([^<]*)<\/h2>/g)].map((m) => `#${m[1]} ${m[2]}`);
  const links = [...(page.match(/<ul class="parts">[\s\S]*?<\/ul>/)?.[0] ?? "").matchAll(/<a href="(#[\w-]+)">([^<]*)<\/a>/g)].map((m) => `${m[1]} ${m[2]}`);
  return headings.length === (page.match(/<h2[ >]/g)?.length ?? 0) && headings.join() === links.join() ? [] : [`${links.length} links for ${headings.length} headings`];
}

test("the page about it opens with a link to each of its parts", () => {
  for (const page of [about, aboutAr]) assert.deepEqual(partFaults(page), []);
  assert.deepEqual(partFaults(broken('<li><a href="#checked">How they are checked</a></li>', "", about)), ["4 links for 5 headings"]);
});

// --- black and white, the pinned name, the sign of a press, the Arabic floor ----------------------------------------------

const style = readFileSync(join(REPO, "web/src/landing.css"), "utf8");
const svgOf = (src: string) => String(files.get(src.slice("/landing/".length)) ?? "");
/** A colour that says something: not a grey, nor the day's --mute in which the second word of the figure is drawn. */
const hued = (svg: string) => (svg.match(/#[0-9a-f]{6}\b/gi) ?? []).some((c) => c.toLowerCase() !== "#5b5854" && !(c.slice(1, 3) === c.slice(3, 5) && c.slice(3, 5) === c.slice(5, 7)));

/** What is wrong in black and white: a picture the page names with none of its own, one with a colour in it, and one whose day
 *  picture has a coloured letter and which draws no line under it. */
function monoFaults(page: string, bw: Readonly<Record<string, string>>): string[] {
  const named = [...new Set([...page.matchAll(/ (?:src|data-src|data-a|data-b)="(\/landing\/[^"]*\.svg)"/g)].map((m) => m[1]))];
  const lines = (svg: string) => svg.match(/<line /g)?.length ?? 0;
  return named.flatMap((day) => {
    const mono = bw[day];
    if (!mono || !svgOf(mono)) return [`${day}: none in black and white`];
    return [...(hued(svgOf(mono)) ? [`${day}: a colour in black and white`] : []),
      // (the shading behind a word, by day a colour of its own, is no letter)
      ...(hued(svgOf(day).replace(/<rect [^>]*rx="6"[^>]*>/g, "")) && lines(svgOf(mono)) <= lines(svgOf(day)) ? [`${day}: a coloured letter and no line`] : [])];
  });
}

test("in black and white every picture is the one drawn for it: no colour, a line under what is coloured by day", () => {
  assert.deepEqual(monoFaults(html, manifest.bw), []);
  assert.deepEqual(monoFaults(ar, manifest.bw), []);
  assert.deepEqual(JSON.parse(html.match(/<script type="application\/json" id="bw">([\s\S]*?)<\/script>/)![1]), manifest.bw);
  assert.doesNotMatch(style, /data-theme=mono\][^{]*img\{filter/);
  const coloured = manifest.pairs["qasr-fath"].a.src;
  assert.ok(hued(svgOf(coloured)), "a picture with a coloured letter to try");
  assert.deepEqual(monoFaults(html, { ...manifest.bw, [coloured]: coloured }), [`${coloured}: a colour in black and white`, `${coloured}: a coloured letter and no line`], "broken input: the day picture");
  const { [coloured]: _gone, ...less } = manifest.bw;
  assert.deepEqual(monoFaults(html, less), [`${coloured}: none in black and white`]);
});

/** What is wrong with what is shown as the page is taken up in `theme`, and at a press. */
function shownFaults(theme: string | null): string[] {
  const img = (src: string) => { const el = { src, dataset: {} as Record<string, string>, getAttribute: () => el.src, previousElementSibling: null, alt: "" }; return el; };
  const pictures = [img("/x/a.svg")], key = element({ "data-src": "/x/b.svg", "aria-label": "b", "data-same": "", "data-rawi": "b" });
  const elements: Record<string, object> = { readers: element({ "data-says": "{0}" }, [element({ "aria-checked": "true" }), key]), pairs: element(), layouts: element(), taps: element(), cards: element(), fatihah: pictures[0], bw: { textContent: JSON.stringify({ "/x/a.svg": "/x/a-bw.svg", "/x/b.svg": "/x/b-bw.svg" }) } };
  const doc = { documentElement: { classList: { add: () => {} }, dir: "ltr", getAttribute: () => theme }, getElementById: (id: string) => (elements[id] ??= element()), querySelectorAll: () => pictures };
  const had = (globalThis as { Image?: unknown }).Image;
  // (a picture that has arrived at once)
  (globalThis as { Image?: unknown }).Image = class { src = ""; decode = () => ({ then: (f: () => void) => f() }); };
  try {
    start(doc as unknown as Document, () => ({ setItem: () => {} }));
    const atLoad = pictures[0].src;
    key.on.click?.();
    return [atLoad, pictures[0].src];
  } finally { (globalThis as { Image?: unknown }).Image = had; }
}

test("a picture is changed for its black-and-white one as the page is taken up and at a press, and only then", () => {
  assert.deepEqual(shownFaults("mono"), ["/x/a-bw.svg", "/x/b-bw.svg"]);
  for (const theme of [null, "night"]) assert.deepEqual(shownFaults(theme), ["/x/a.svg", "/x/b.svg"]);
  assert.equal(shownAs("/x/c.svg", "mono", {}), "/x/c.svg", "one with none of its own is let be");
});

/** What hides the reading's name on a phone: it is no line of its own, or does not stay under the pinned page. */
function nameUnderFaults(page: string, css: string): string[] {
  const phone = appliesAt(css, 390, 844);
  return [...(/<p class="who" aria-live="polite"><b id="who">/.test(page) ? [] : ["the name is not a line of its own"]),
    ...(/\.js \.who\{position:sticky;top:var\(--pinned\)/.test(phone) && /--pinned:calc\([^;]*var\(--fh\) \/ var\(--fw\)/.test(phone) ? [] : ["it does not stay under the page"]),
    ...(/class="wrap" style="--fw:\d+;--fh:\d+"/.test(page) ? [] : ["the picture's sides are not said"])];
}

test("on a phone the reading's name stays under the pinned page", () => {
  for (const page of [html, ar]) assert.deepEqual(nameUnderFaults(page, style), []);
  assert.deepEqual(nameUnderFaults(html, broken(".js .who{position:sticky;", ".js .who{", style)), ["it does not stay under the page"]);
  assert.deepEqual(nameUnderFaults(broken(/ style="--fw[^"]*"/, ""), style), ["the picture's sides are not said"]);
});

/** What of the word figure can be pressed and does not say so by its shape. */
function signFaults(page: string, css: string): string[] {
  const got = [...page.matchAll(/<button [^>]*data-word="(\d)"[^>]*style="([^"]*)"><\/button>(<i aria-hidden="true" style="([^"]*)"><\/i>)?/g)];
  return [...got.filter((b) => b[4] !== b[2]).map((b) => `word ${b[1]} has no frame of its own size`), ...(got.length === 3 ? [] : [`${got.length} words`]),
    ...(/\n\.taps i\{[^}]*border:[\d.]+px dashed/.test(css) && css.includes(".taps button[aria-checked=true]+i{display:none}") ? [] : ["no dashed frame, or one on the word in hand"])];
}

test("each word that can be pressed has a dashed frame, the one in hand its full one", () => {
  for (const page of [html, ar]) assert.deepEqual(signFaults(page, style), []);
  assert.deepEqual(signFaults(broken(/<\/button><i aria-hidden="true" style="[^"]*"><\/i>/, "</button>"), style), ["word 0 has no frame of its own size"]);
  assert.deepEqual(signFaults(html, broken("px dashed var(--madder)", "px solid var(--madder)", style)), ["no dashed frame, or one on the word in hand"]);
});

/** The selectors of the front page that set words under 14.5 px and are not set up again in Arabic. */
function floorFaults(css: string): string[] {
  const rules = [...css.replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/([^{}]+)\{([^{}]*)\}/g)];
  const last = (selector: string) => selector.trim().split(/[ >]/).at(-1)!;
  const lifted = new Set(rules.filter((r) => r[1].includes(":root[lang=ar]") && r[2].includes("font-size:14.5px")).flatMap((r) => /:is\(([^()]*)\)\s*$/.exec(r[1])![1].split(",").map(last)));
  return rules.filter((r) => Number(/font-size:([\d.]+)px/.exec(r[2])?.[1] ?? 99) < 14.5)
    .flatMap((r) => r[1].split(",")).filter((s) => !s.includes(".about") && !lifted.has(last(s))).map((s) => s.trim());
}

test("nothing Arabic on the front page is set under 14.5 px", () => {
  assert.deepEqual(floorFaults(style), []);
  assert.deepEqual(floorFaults(`${style}\n.hero .tiny{font-size:13px}`), [".hero .tiny"], "broken input: a line of 13 px");
  assert.ok(floorFaults(style.replace(/font-size:14\.5px/g, "font-size:14px")).includes(".key"));
});
