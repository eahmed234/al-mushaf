/**
 * web/landing.html, web/about.html and web/privacy.html, the landing page, the page about the muṣḥaf and the privacy page, have
 * places left open, `{{a.b.c}}`, filled here at build time, so that each reads whole with JavaScript off:
 *
 * - the name and the contact address (src/name.ts) and the mark (src/mark.ts);
 * - the site's address (src/store.ts), which a link's preview needs whole;
 * - the verse of al-Shāṭibiyyah it quotes, read from data/matn/ (the one place the poems' text is kept);
 * - the bibliography, `<!--books-->` (src/books.ts), and the credits, `<!--credits-->` (src/credits.ts), on the page about it, each
 *   title a link to the copy that was read, each licence to its text;
 * - the pictures' names, sizes and what is computed of them (`{{fatihah.warsh.same}}`), from
 *   web/public/landing/pictures.json (scripts/landing.ts draws them: run it first); the words of those pictures,
 *   `<!--words-->`, and which picture is each one's in black and white, `<!--bw-->`; and for each word of the word figure (`{{cards.0}}`) its verse of a poem and its cite;
 * - `<!--theme-->`, the app's first script (web/index.html), so that these pages take the page colour chosen in the app.
 *
 * The app's page, web/index.html, has one such part, `<!--preview-->`: what a link to it is shown with.
 *
 * Each is made in Arabic too, at /ar/, /ar/about/ and /ar/privacy/, of the same source: `arabicPage` puts its sentences in Arabic
 * (scripts/landing_ar.ts) and turns it to run from the right, and `values(…, "ar")` fills it with the Arabic of what is computed.
 *
 * vite.config.ts takes `landingPlugin()`.
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";
import { WORKS, workUrl } from "../src/books.ts";
import { CREDITS, unbroken } from "../src/credits.ts";
import { MARK, MARK_BOX } from "../src/mark.ts";
import { CONTACT, NAME, NAME_AR, SITE } from "../src/name.ts";
import { arDigits, said, saidFull, saidQari, useLang } from "../src/i18n.ts";
import { LANG_NAMES, SITE_PAGES, type Lang } from "../src/lang.ts";
import { shahidLine } from "../src/shawahid.ts";
import { site, type Rawi } from "./drawn.ts";
import type { Manifest } from "./landing.ts";
import { aloneAr, ANALYTICS, andAr, LANDING_AR } from "./landing_ar.ts";

const MANIFEST = fileURLToPath(new URL("../public/landing/pictures.json", import.meta.url));
const MATN = fileURLToPath(new URL("../../data/matn/", import.meta.url));
const APP = fileURLToPath(new URL("../index.html", import.meta.url));
const TOKENS = fileURLToPath(new URL("../src/tokens.css", import.meta.url));

/** The two halves of a verse of a poem (data/matn/{poem}.yaml). */
export function verse(poem: "shatibiyyah" | "durrah", n: number): { a: string; b: string } {
  const m = readFileSync(`${MATN}${poem}.yaml`, "utf8").match(new RegExp(`^\\s*${n}: \\[(.*?), (.*?)\\]\\s*$`, "m"));
  if (!m) throw new Error(`data/matn/${poem}.yaml has no verse ${n}`);
  return { a: m[1], b: m[2] };
}

/** The names of the page in Arabic, by their English: each rāwī's, alone and with his imam's, and each imam's. */
function namesAr(ruwat: readonly Rawi[]): Map<string, string> {
  useLang("ar");
  try {
    return new Map(ruwat.flatMap((r) => {
      const imam = saidQari(r.qari, r.qariEn);
      return [[r.full, saidFull(r)], [r.full.split(" ʿan ")[0], aloneAr(r.ar)], [r.qariEn, imam], [r.qariEn.replace(" al-ʿĀshir", ""), aloneAr(imam)]] as [string, string][];
    }));
  } finally { useLang("en"); }
}
/** Who else has the rāwī's page of al-Fātiḥah (scripts/landing.ts `sameAs`), in Arabic. */
export function sameAr(rawi: string, fatihah: Manifest["fatihah"], ruwat: readonly Rawi[]): string {
  const o = ruwat.filter((r) => r.id !== rawi && fatihah[r.id].src === fatihah[rawi].src).map((r) => r.ar);
  return o.length ? LANDING_AR["The same page for {0}."].replace("{0}", andAr(o)) : LANDING_AR["No other reader has this page."];
}

/** The sentence in Arabic; null where it has none. One with nothing to read in it (a mark, a number, a filled place) is itself. */
const arabicOf = (en: string, names: ReadonlyMap<string, string>): string | null =>
  (Object.hasOwn(LANDING_AR, en) ? LANDING_AR[en] : names.get(en) ?? (/\p{L}/u.test(en.replace(/\{\{[^}]*\}\}/g, "")) ? null : en));
/** What of a tag is read out or shown. */
const READ = /( (?:aria-label|alt|title|data-says(?:-[ab])?|data-on|data-off|data-badal|data-imala)=")([^"]*)(")/g;
const META = /^<meta (?:name="description"|property="og:(?:title|description|image:alt)") content="/;

/** A page's source in Arabic: its sentences, its direction, and no first script (/ sends an Arabic reader here; from here nobody is
 *  sent on). `used`: the English of each sentence met. Fails on one that has no Arabic. */
export function arabicPage(template: string, used: Set<string> = new Set()): string {
  const names = namesAr(site().ruwat);
  const say = (s: string): string => {
    const [, before, text, after] = s.match(/^(\s*)([\s\S]*?)(\s*)$/)!, en = text.replace(/\s+/g, " ");
    if (!en) return s;
    const ar = arabicOf(en, names);
    if (ar === null) throw new Error(`scripts/landing_ar.ts has no Arabic for "${en}"`);
    used.add(en);
    return before + ar + after;
  };
  return template.replace(/<!--[\s\S]*?-->|<script>[\s\S]*?<\/script>\n?|<svg[\s\S]*?<\/svg>|<a [^>]*data-lang[\s\S]*?<\/a>|<[^>]+>|[^<]+/g, (part) => {
    if (part.startsWith("<script>")) return "";
    if (/^<(?:!--|svg|a [^>]*data-lang)/.test(part)) return part;
    if (part === '<html lang="en">') return '<html lang="ar" dir="rtl">';
    if (!part.startsWith("<")) return say(part);
    if (META.test(part)) return part.replace(/( content=")([^"]*)(")/, (_, a: string, s: string, b: string) => a + say(s) + b);
    return part.replace(READ, (_, a: string, s: string, b: string) => a + say(s) + b);
  });
}

/** The script that sets a page's colour before anything is painted: the app's own (web/index.html), run again when the
 *  device turns to night or back and when Back brings the page out of the browser's memory. `opening`: the browser's bars
 *  take the ground of the front page's opening (tokens.css `--madder`), not the page's. */
export function themeScript(opening: boolean, app = readFileSync(APP, "utf8"), tokens = readFileSync(TOKENS, "utf8")): string {
  const sets = /<script>\n([\s\S]*?)<\/script>/.exec(app)?.[1];
  if (!sets?.includes('"data-theme"')) throw new Error("index.html's first script does not set the page colour");
  const ground = (theme: string) => {
    const colour = new RegExp(`:root\\[data-theme=${theme}\\] \\{[^}]*?--opening: (#[0-9a-fA-F]{6})`).exec(tokens)?.[1];
    if (!colour) throw new Error(`tokens.css has no --opening for ${theme}`);
    return colour;
  };
  const over = opening ? { night: ground("night"), mono: ground("mono") } : {};
  return `<script>
(function () {
  var root = document.documentElement, meta = document.querySelector("meta[name=theme-color]"), day = meta.getAttribute("content"), over = ${JSON.stringify(over)};
  function set() {
    root.removeAttribute("data-theme");
    meta.setAttribute("content", day);
${sets}    var o = over[root.getAttribute("data-theme")];
    if (o) meta.setAttribute("content", o);
  }
  set();
  window.addEventListener("pageshow", set);
  try { matchMedia("(prefers-color-scheme: dark)").addEventListener("change", set); } catch (e) {}
})();
</script>`;
}

/** The cards of the word figure: for each word, what the page says of it in `lang`, its verse and where its press lies in
 *  the picture (the middle and the size, in hundredths). The words alone are all set at one scale. */
function cardValues(manifest: Manifest, lang: Lang) {
  const cards = manifest.cards ?? [], widest = Math.max(...cards.flatMap((c) => [c.warsh.w, c.hafs.w]));
  const { ruwat, surahs } = site(), warsh = ruwat.find((r) => r.id === "warsh")!;
  const pct = (v: number) => (100 * v).toFixed(1);
  useLang(lang);
  try {
    return cards.map((c) => {
      if (c.shahid.verses.length !== 1) throw new Error(`${c.slot}: the card shows one verse, not ${c.shahid.verses.length}`);
      const surah = surahs[Number(c.slot.split(":")[0]) - 1], [x, y, w, h] = c.box;
      return {
        ...c,
        // (two words of one āyah are told apart by the word itself)
        name: lang === "ar" ? `${c.text} · ${surah.name} ${arDigits(c.ayah)} · ${saidFull(warsh)}` : `${c.text} · ${surah.en} ${c.ayah} · ${warsh.full}`,
        cite: said(shahidLine(c.shahid)),
        verse: verse(c.shahid.poem, c.shahid.verses[0]),
        at: { x: pct(x + w / 2), y: pct(y + h / 2), w: pct(w), h: pct(h) },
        share: { warsh: `${pct(c.warsh.w / widest)}%`, hafs: `${pct(c.hafs.w / widest)}%` },
      };
    });
  } finally { useLang("en"); }
}

/** What the places of the page are filled with. */
export function values(manifest: Manifest, lang: Lang = "en") {
  const [x0, y0, x1, y1] = MARK_BOX, other = lang === "ar" ? "en" : "ar", { ruwat } = site();
  return {
    ...manifest,
    ...(lang === "ar" ? { fatihah: Object.fromEntries(ruwat.map((r) => [r.id, { ...manifest.fatihah[r.id], same: sameAr(r.id, manifest.fatihah, ruwat) }])) } : {}),
    // the page's own address, those of its two in its language, and the other language's
    front: lang === "ar" ? "/ar/" : "/",
    here: SITE_PAGES[lang],
    other: { lang: other, name: LANG_NAMES[other], ...SITE_PAGES[other] },
    origin: SITE,
    contact: CONTACT,
    analytics: ANALYTICS[lang],
    name: lang === "ar" ? NAME_AR : NAME,
    name_ar: NAME_AR,
    mark: { d: MARK, box: `${x0 - 1} ${y0 - 1} ${x1 - x0 + 2} ${y1 - y0 + 2}` },
    cards: cardValues(manifest, lang),
    why: manifest.why[lang],
    // the pages of the layouts are shown in one frame, the tallest one's
    sheet: Object.values(manifest.pages).reduce((a, p) => (p.h / p.w > a.h / a.w ? p : a)),
  };
}

const escape = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** The books by what they are read for: the title, a link to the copy that was read, with its Arabic beside it on the English page;
 *  then the author and the print. */
export const landingBooks = (lang: Lang = "en"): string => WORKS.map((g) => `<h3>${escape(g.for[lang])}</h3><ul class="works">${g.works.map((w) =>
  `<li><a href="${escape(workUrl(w, lang))}">${escape(w.title[lang])}</a>${lang === "ar" ? "" : `<span class="ar" lang="ar" dir="rtl">${escape(w.title.ar)}</span>`}` +
  `<span class="by">${escape(w.author[lang])}. ${escape(unbroken(w.print[lang]))}</span></li>`).join("")}</ul>`).join("");

/** The credits of the site: others' work, each name a link to its home. What is in the phone app alone is left to it, what is ours to
 *  the page's own words, and the books to the bibliography. */
export const landingCredits = (lang: Lang = "en"): string => `<ul class="credits">${CREDITS.filter((c) => !c.app && !c.ours && !c.books).map((c) => {
  const name = `<b>${escape(c.name[lang])}</b>`, licence = c.licence && escape(c.licence[lang]);
  return `<li><div>${c.url ? `<a href="${escape(c.url)}">${name}</a>` : name}${c.what ? ` ${escape(c.what[lang])}` : ""}</div>${licence ? ` <span>${c.text ? `<a href="${escape(c.text)}">${licence}</a>` : licence}` +
    `${c.also ? ` · <a href="${escape(c.also.text)}">${escape(c.also.name[lang])}</a>` : ""}</span>` : ""}</li>`;
}).join("")}</ul>`;

/** `html` with every `{{path}}` filled from `from`, and the books and the credits put in; fails on one that names nothing. */
export function fillLanding(html: string, from: object, lang: Lang = "en"): string {
  const held = (k: "words" | "bw") => () => JSON.stringify((from as { words?: unknown; bw?: unknown })[k] ?? {});
  return html.replace("<!--books-->", () => landingBooks(lang)).replace("<!--credits-->", () => landingCredits(lang))
    .replace("<!--theme-->", () => themeScript(false)).replace("<!--theme:opening-->", () => themeScript(true)).replace("<!--words-->", held("words")).replace("<!--bw-->", held("bw"))
    .replace(/\{\{([\w.-]+)\}\}/g, (all, path: string) => {
    const v = path.split(".").reduce<unknown>((o, k) => (o && typeof o === "object" && Object.hasOwn(o, k) ? (o as Record<string, unknown>)[k] : undefined), from);
    if (typeof v !== "string" && typeof v !== "number") throw new Error(`nothing for ${all}`);
    return escape(String(v));
  });
}

function pictures(): Manifest {
  try { return JSON.parse(readFileSync(MANIFEST, "utf8")) as Manifest; }
  catch (e) { throw new Error(`${MANIFEST}: draw the landing page's pictures first: node scripts/landing.ts (${(e as Error).message})`); }
}
export function landingHtml(html: string, lang: Lang = "en"): string {
  return fillLanding(html, values(pictures(), lang), lang);
}
/** The part of the app's page that is filled here (web/index.html): its tags for a search engine and a link's preview. */
export const PREVIEW = /<!--preview-->[\s\S]*?<!--\/preview-->/;
export function appPageHtml(html: string, manifest: Manifest = pictures()): string {
  if (!PREVIEW.test(html)) throw new Error("index.html has no <!--preview--> part");
  return html.replace(PREVIEW, (part) => fillLanding(part, values(manifest)));
}

/** The Arabic pages have no file: `landing.ar.html` is made of landing.html where it is asked for. */
const ARABIC = /(^|[\\/])(landing|about|privacy)\.ar\.html$/;
export const arabicSource = (file: string): string => arabicPage(readFileSync(fileURLToPath(new URL(`../${ARABIC.exec(file)![2]}.html`, import.meta.url)), "utf8"));
export function landingPlugin(): Plugin {
  return {
    name: "al-mushaf-landing",
    enforce: "pre",
    resolveId: (id) => (ARABIC.test(id) ? id : null),
    load: (id) => (ARABIC.test(id) ? arabicSource(id) : null),
    configureServer(s) {
      s.middlewares.use((req, res, next) => {
        const at = (req.url ?? "").split("?")[0];
        if (!ARABIC.test(at)) { next(); return; }
        s.transformIndexHtml(at, arabicSource(at)).then((html) => { res.setHeader("content-type", "text/html; charset=utf-8"); res.end(html); }, next);
      });
    },
    transformIndexHtml: {
      order: "pre",
      handler: (html, ctx) => (/(^|[\\/])(landing|about|privacy)(\.ar)?\.html$/.test(ctx.filename) ? landingHtml(html, ARABIC.test(ctx.filename) ? "ar" : "en")
        : /(^|[\\/])index\.html$/.test(ctx.filename) ? appPageHtml(html) : html),
    },
  };
}
