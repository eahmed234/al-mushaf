/**
 * The page /decisions/ (web/decisions.html): where the books or the printed muṣḥafs differ, and what is read. The build
 * fills the file's `{{…}}` from build/reconciled/reconciled.json (`python3 -m render.reconciled_data build`; `RECONCILED_JSON`
 * names another), the words drawn from the published readings (decisions_words.ts), so the page reads whole with JavaScript
 * off. The dev server fills it the same way, so what `npm run dev` shows is what ships.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";
import { buildRuwat, type RawiEntry } from "../src/ruwat.ts";
import { MARK, MARK_BOX } from "../src/mark.ts";
import { NAME } from "../src/name.ts";
import { FEATURE_LABELS } from "../src/labels.ts";
import { farshFeature, farshText } from "../src/pack.ts";
import { fold } from "../src/decisions.ts";

export interface Way { value?: string; text: string; name?: string | null }
export interface Place { slot: string; surah: number; ayah: number; name: string }
export interface Word extends Place { rawi: string; stop: boolean; key?: string; ways: Way[] }
export interface Source { kind: "book" | "print" | "other"; ref: string; pages?: string; says: string }
export interface Entry {
  id: string; group: string; title: string; readers: string[] | "all"; places: Place[]; question: string;
  sources: Source[]; reading: string; why: string; ruled: string; words: Word[];
}
export interface Data {
  schema: number;
  rules: { title: string; text: string }[];
  groups: { id: string; title: string; lead?: string }[];
  entries: Entry[];
  books: { slug: string; title: string; author: string; edition?: string }[];
  others: { name: string; edition?: string }[];
}

const REPO = fileURLToPath(new URL("../../", import.meta.url));
export const DATA = join(REPO, "build/reconciled/reconciled.json");
export const dataPath = (): string => process.env.RECONCILED_JSON || DATA;

export function readData(path = dataPath()): Data {
  let text: string;
  try { text = readFileSync(path, "utf8"); } catch { throw new Error(`${path} is missing: run python3 -m render.reconciled_data build`); }
  const d = JSON.parse(text) as Data;
  if (d.schema !== 1) throw new Error(`${path}: schema ${d.schema}, this page reads 1`);
  return d;
}

/** The printed muṣḥafs a source may name (`print`): tools/print_books.json's qāriʾ by qāriʾ, and the King Fahd Complex's. */
const PRINTS: Record<string, string> = {
  qalun: "Qālūn", warsh: "Warsh", ibn_kathir: "Ibn Kathīr", abu_amr: "Abū ʿAmr", ibn_amir: "Ibn ʿĀmir", asim: "ʿĀṣim",
  hamzah: "Ḥamzah", kisai: "al-Kisāʾī", abu_jafar: "Abū Jaʿfar", yaqub: "Yaʿqūb", khalaf: "Khalaf al-ʿĀshir",
};
export const printName = (ref: string): string => {
  if (ref === "kfgqpc") return "King Fahd Complex muṣḥaf";
  if (!(ref in PRINTS)) throw new Error(`decisions: no printed muṣḥaf \`${ref}\``);
  return `Printed muṣḥaf of ${PRINTS[ref]}`;
};

export const escape = (s: string): string =>
  s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** Prose of the data: escaped, its Arabic in its own face and direction. */
const LETTERS = "[\\u0600-\\u06ff\\u0750-\\u077f\\u08a0-\\u08ff\\ufb50-\\ufdff\\ufe70-\\ufeff]+";
const AR = new RegExp(`${LETTERS}(?:[\\s\\u200c\\u200d]+${LETTERS})*`, "g");
export const prose = (s: string): string => escape(s.trim()).replace(AR, (m) => `<bdi lang="ar" class="ar">${m}</bdi>`);
/** Its paragraphs. */
const paras = (s: string, cls = ""): string =>
  s.trim().split(/\n{2,}/).map((p) => `<p${cls ? ` class="${cls}"` : ""}>${prose(p)}</p>`).join("");

export const ordinal = (i: number): string =>
  ["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth", "Ninth", "Tenth", "Eleventh", "Twelfth"][i] ?? `${i + 1}th`;

const date = (iso: string): string =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

/** The app, at this rāwī's page, the word shown (share.ts `ayahLink`). */
export const appLink = (rawi: string, slot: string): string => `/read/#r=${rawi}&at=${slot}&ay=1`;

type Ruwat = Map<string, RawiEntry>;
export const ruwat = (): Ruwat =>
  new Map(buildRuwat(readFileSync(join(REPO, "mushaf_core/ruwat.py"), "utf8"), readFileSync(join(REPO, "data/readers.yaml"), "utf8")).map((r) => [r.id, r]));

/** The names of a list of rāwīs: both of a qāriʾ's as the qāriʾ. */
export function readerNames(ids: string[] | "all", of: Ruwat): string[] {
  if (ids === "all") return ["All readers"];
  const out: string[] = [], done = new Set<string>();
  for (const id of ids) {
    if (done.has(id)) continue;
    const r = of.get(id);
    if (!r) throw new Error(`decisions: no rāwī \`${id}\``);
    const pair = [...of.values()].filter((x) => x.qari === r.qari).map((x) => x.id);
    if (pair.every((x) => ids.includes(x))) {
      out.push(r.qariEn);
      pair.forEach((x) => done.add(x));
    } else {
      out.push(r.label);
      done.add(id);
    }
  }
  return out;
}

const placeName = (p: Place): string => `${p.name} ${p.surah}:${p.ayah}`;

/** An entry's places, one āyah once; each opens the app at the entry's first reader. */
function places(e: Entry): string {
  const rawi = e.readers === "all" ? "hafs" : e.words[0]?.rawi ?? e.readers[0];
  const seen = new Map<string, Place>();
  for (const p of e.places) if (!seen.has(placeName(p))) seen.set(placeName(p), p);
  return [...seen.values()].map((p) => `<a href="${escape(appLink(rawi, p.slot))}">${escape(placeName(p))}</a>`).join(", ");
}

const FEATURES: Record<string, string> = FEATURE_LABELS;

/** What a way is called beside its word: a farsh word's feature, another key's name. */
function wayName(word: Word, way: Way): string {
  if (way.value === undefined) return "";
  if (word.key?.startsWith("farsh:")) {
    const f = farshFeature(way.value);
    if (!f) return "";
    if (!FEATURES[f]) throw new Error(`decisions: no name for the feature \`${f}\``);
    return `with ${FEATURES[f]}`;
  }
  return way.name ?? way.value;
}

/** The ways of a word: each drawn once, under it the ordinals and the names of the ways written so. */
function ways(word: Word, svg: string[]): string {
  const rows: { svg: string; text: string; at: number[]; names: string[] }[] = [];
  word.ways.forEach((w, i) => {
    const feature = word.key?.startsWith("farsh:") && w.value !== undefined ? farshText(w.value) !== w.value ? wayName(word, w) : "" : "";
    const same = rows.find((r) => r.text === w.text + feature);
    const name = wayName(word, w);
    if (same) {
      same.at.push(i);
      if (name) same.names.push(name);
    } else rows.push({ svg: svg[i], text: w.text + feature, at: [i], names: name ? [name] : [] });
  });
  const many = word.ways.length > 4;
  const only = word.ways.length === 1;
  const items = rows.map((r) => {
    const label = only ? "" : `<b>${r.at.map(ordinal).join(", ")}</b>`;
    const names = r.names.length ? `<span class="name">${r.names.map(prose).join(many || r.names.length > 1 ? "; " : "")}</span>` : "";
    return `<li${r.at[0] === 0 && !only ? ' class="first"' : ""}>${r.svg}${label}${names}</li>`;
  });
  return `<ol class="ways${many ? " many" : ""}">${items.join("")}</ol>`;
}

function wordBlock(e: Entry, word: Word, svg: string[], of: Ruwat): string {
  const who = of.get(word.rawi)!.label;
  const where = `${who}, ${placeName(word)}${word.stop ? ", stopping on the word" : ""}`;
  const several = e.words.length > 1 || word.stop || e.readers === "all" || e.readers.length > 1;
  return `<figure class="word">${ways(word, svg)}<figcaption>${several ? `<span>${escape(where)}</span> ` : ""}` +
    `<a class="open" href="${escape(appLink(word.rawi, word.slot))}">Open in the app<span class="sr-only">: ${escape(where)}</span></a></figcaption></figure>`;
}

function source(s: Source, titles: Map<string, string>): string {
  const name = s.kind === "book" ? titles.get(s.ref) : s.kind === "print" ? printName(s.ref) : s.ref;
  if (!name) throw new Error(`decisions: no book \`${s.ref}\``);
  const pages = s.pages ? `<span class="pages">${/^\d+$/.test(s.pages) ? "p." : /^[\d, -]+$/.test(s.pages) ? "pp." : ""} ${escape(s.pages)}</span>` : "";
  return `<li><span class="book">${s.kind === "book" ? `<cite>${prose(name)}</cite>` : prose(name)} ${pages}</span> <span class="says">${prose(s.says)}</span></li>`;
}

function entry(e: Entry, drawn: Map<Word, string[]>, of: Ruwat, titles: Map<string, string>): string {
  const names = readerNames(e.readers, of);
  const surahs = [...new Set([...e.places, ...e.words].map((p) => p.surah))].sort((a, b) => a - b);
  const haystack = fold([e.title, ...e.places.map(placeName), ...e.words.map(placeName), ...names,
    ...(e.readers === "all" ? [] : e.readers.map((r) => `${of.get(r)!.en} ${of.get(r)!.qariEn} ${of.get(r)!.ar}`))].join(" "));
  const readers = e.readers === "all" ? "all" : e.readers.join(" ");
  return `<article class="entry" id="${escape(e.id)}" data-readers="${readers}" data-surahs="${surahs.join(" ")}" data-find="${escape(haystack)}">
<header>
<p class="where"><span class="who">${names.map(escape).join(", ")}</span>${e.places.length ? `<span class="places">${places(e)}</span>` : ""}</p>
<h3><a href="#${escape(e.id)}">${prose(e.title)}</a></h3>
</header>
${e.words.length ? `<div class="words">${e.words.map((w) => wordBlock(e, w, drawn.get(w)!, of)).join("")}</div>` : ""}
<h4>The question</h4>
${paras(e.question)}
<h4>What the sources say</h4>
<ul class="sources">${e.sources.map((s) => source(s, titles)).join("")}</ul>
<div class="read"><h4>What is read here</h4>${paras(e.reading)}</div>
<h4>Why</h4>
${paras(e.why)}
<footer><span>Decided ${date(e.ruled)}</span><button type="button" class="copy" data-id="${escape(e.id)}" hidden>Copy link<span class="sr-only"> to: ${escape(e.title)}</span></button></footer>
</article>`;
}

export async function fillDecisions(html: string, d: Data = readData()): Promise<string> {
  const { drawWords } = await import("./decisions_words.ts");     // (it loads the shaper and the packs: not on reading the config)
  const all = d.entries.flatMap((e) => e.words);
  const { defs, svg } = await drawWords(all);
  const drawn = new Map(all.map((w, i) => [w, svg[i]]));
  const of = ruwat(), titles = new Map(d.books.map((b) => [b.slug, b.title]));
  const groups = d.groups.map((g) => ({ ...g, entries: d.entries.filter((e) => e.group === g.id) })).filter((g) => g.entries.length);

  const inUse = new Set(d.entries.flatMap((e) => (e.readers === "all" ? [] : e.readers)));
  const surahs = new Map([...d.entries.flatMap((e) => [...e.places, ...e.words])].map((p) => [p.surah, p.name]));
  const prints = [...new Set(d.entries.flatMap((e) => e.sources.filter((s) => s.kind === "print").map((s) => s.ref)))];

  const values: Record<string, string> = {
    name: escape(NAME),
    mark: MARK, markbox: MARK_BOX.join(" "),
    defs,
    count: String(d.entries.length),
    readers: [...of.values()].filter((r) => inUse.has(r.id)).map((r) => `<option value="${r.id}">${escape(r.label)}</option>`).join(""),
    surahs: [...surahs].sort((a, b) => a[0] - b[0]).map(([n, name]) => `<option value="${n}">${n}. ${escape(name)}</option>`).join(""),
    rules: d.rules.length
      ? `<section id="sec-rules" aria-labelledby="h-rules"><h2 id="h-rules">How a place is decided</h2><dl class="rules">${d.rules.map((r) => `<div><dt>${prose(r.title)}</dt><dd>${paras(r.text)}</dd></div>`).join("")}</dl></section>`
      : "",
    contents: groups.map((g) => `<li><a href="#group-${escape(g.id)}">${prose(g.title)}</a> <span>${g.entries.length}</span></li>`).join(""),
    groups: groups.map((g) => `<section class="group" id="group-${escape(g.id)}" aria-labelledby="h-${escape(g.id)}"><h2 id="h-${escape(g.id)}">${prose(g.title)}</h2>${g.lead ? paras(g.lead, "lead") : ""}
${g.entries.map((e) => entry(e, drawn, of, titles)).join("\n")}</section>`).join("\n"),
    books: [
      ...d.books.map((b) => `<li><cite>${prose(b.title)}</cite>, ${prose(b.author)}${b.edition ? `. ${prose(b.edition)}` : ""}</li>`),
      ...d.others.map((o) => `<li>${prose(o.name)}${o.edition ? `. ${prose(o.edition)}` : ""}</li>`),
    ].join(""),
    prints: prints.length
      ? `<h3>Printed muṣḥafs</h3><ul>${prints.some((p) => p !== "kfgqpc") ? `<li>The coloured muṣḥafs of the single readers (${prints.filter((p) => p !== "kfgqpc").map((p) => escape(PRINTS[p])).join(", ")}), sixth edition, 2025.</li>` : ""}${prints.includes("kfgqpc") ? "<li>The muṣḥafs of the King Fahd Glorious Qurʾān Printing Complex.</li>" : ""}</ul>`
      : "",
  };
  return html.replace(/\{\{([a-z]+)\}\}/g, (_, k: string) => {
    if (!(k in values)) throw new Error(`decisions.html: nothing fills {{${k}}}`);
    return values[k];
  });
}

export const decisionsPlugin = (): Plugin => ({
  name: "al-mushaf-decisions",
  configureServer(server) {
    server.watcher.add([dataPath(), join(REPO, "web/decisions.html")]);
    server.watcher.on("change", (p) => { if (p === dataPath()) server.hot.send({ type: "full-reload" }); });
  },
  transformIndexHtml: {
    order: "pre",
    handler: (html, ctx) => (ctx.filename.endsWith("decisions.html") ? fillDecisions(html) : undefined),
  },
});
