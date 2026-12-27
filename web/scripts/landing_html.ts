/**
 * web/landing.html is the landing page with places left open, `{{a.b.c}}`, filled here at build time, so that the page
 * reads whole with JavaScript off:
 *
 * - the name (src/name.ts) and the mark (src/mark.ts);
 * - the site's address (src/store.ts), which a link's preview needs whole;
 * - the verse of al-Shāṭibiyyah it quotes, read from data/matn/ (the one place the poems' text is kept);
 * - the credits, `<!--credits-->` (src/credits.ts), each licence a link to its text;
 * - the pictures' names, sizes and what is computed of them (`{{fatihah.warsh.same}}`, `{{distinct_words}}`), from
 *   web/public/landing/pictures.json (scripts/landing.ts draws them: run it first).
 *
 * vite.config.ts takes `landingPlugin()`.
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";
import { CREDITS } from "../src/credits.ts";
import { MARK, MARK_BOX } from "../src/mark.ts";
import { NAME, NAME_AR } from "../src/name.ts";
import { DEFAULT_ORIGIN } from "../src/store.ts";
import type { Manifest } from "./landing.ts";

const MANIFEST = fileURLToPath(new URL("../public/landing/pictures.json", import.meta.url));
const MATN = fileURLToPath(new URL("../../data/matn/", import.meta.url));

/** The two halves of a verse of a poem (data/matn/{poem}.yaml). */
export function verse(poem: "shatibiyyah" | "durrah", n: number): { a: string; b: string } {
  const m = readFileSync(`${MATN}${poem}.yaml`, "utf8").match(new RegExp(`^\\s*${n}: \\[(.*?), (.*?)\\]\\s*$`, "m"));
  if (!m) throw new Error(`data/matn/${poem}.yaml has no verse ${n}`);
  return { a: m[1], b: m[2] };
}

const WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen",
  "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"];

/** What the places of the page are filled with. */
export function values(manifest: Manifest) {
  const [x0, y0, x1, y1] = MARK_BOX;
  return {
    ...manifest,
    origin: DEFAULT_ORIGIN,
    name: NAME,
    name_ar: NAME_AR,
    mark: { d: MARK, box: `${x0 - 1} ${y0 - 1} ${x1 - x0 + 2} ${y1 - y0 + 2}` },
    verse: verse("shatibiyyah", 445),
    distinct_words: WORDS[manifest.distinct],
    // the two words are set at one scale: each one's width as a share of the wider's
    word_share: Object.fromEntries(Object.entries(manifest.word).map(([k, p]) => [k, `${(100 * p.w / Math.max(manifest.word.warsh.w, manifest.word.hafs.w)).toFixed(1)}%`])),
  };
}

const escape = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** The credits of the site: what is in the phone app alone is left to it. */
export const landingCredits = (): string => `<ul>${CREDITS.filter((c) => !c.app).map((c) => {
  const links = [c.licence && (c.text ? `<a href="${escape(c.text)}">${escape(c.licence.en)}</a>` : escape(c.licence.en)), c.url && `<a href="${escape(c.url)}">Its site</a>`].filter(Boolean);
  return `<li><b>${escape(c.name.en)}</b> ${escape(c.what.en)}${links.length ? ` <span>${links.join(" · ")}</span>` : ""}</li>`;
}).join("")}</ul>`;

/** `html` with every `{{path}}` filled from `from`, and the credits put in; fails on one that names nothing. */
export function fillLanding(html: string, from: object): string {
  return html.replace("<!--credits-->", landingCredits).replace(/\{\{([\w.-]+)\}\}/g, (all, path: string) => {
    const v = path.split(".").reduce<unknown>((o, k) => (o && typeof o === "object" && Object.hasOwn(o, k) ? (o as Record<string, unknown>)[k] : undefined), from);
    if (typeof v !== "string" && typeof v !== "number") throw new Error(`landing.html: nothing for ${all}`);
    return escape(String(v));
  });
}

export function landingHtml(html: string): string {
  let manifest: Manifest;
  try { manifest = JSON.parse(readFileSync(MANIFEST, "utf8")) as Manifest; }
  catch (e) { throw new Error(`${MANIFEST}: draw the landing page's pictures first: node scripts/landing.ts (${(e as Error).message})`); }
  return fillLanding(html, values(manifest));
}

export function landingPlugin(): Plugin {
  return {
    name: "al-mushaf-landing",
    transformIndexHtml: { order: "pre", handler: (html, ctx) => (/(^|[\\/])landing\.html$/.test(ctx.filename) ? landingHtml(html) : html) },
  };
}
