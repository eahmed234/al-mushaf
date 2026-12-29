/**
 * The readings beside the twenty in the app (docs/render.md §7, "Other ways of Ḥafṣ"): their tree, opened only for a reader
 * who turns them on and never stored; their names; and what the choices say of a reading that has ways: the switch between
 * it and the rāwī's own, the warning, and the ways it stands in. No DOM.
 */
import { esc } from "./a11y.ts";
import { chainSaid, named, saidCites, t, waySaid } from "./i18n.ts";
import { citeLine } from "./options.ts";
import { Readings, type BesideReading, type DataIndex } from "./readings.ts";
import { rawiOf, type RawiEntry } from "./ruwat.ts";
import type { DataSource } from "./source.ts";
import { booksOf, NAMED, type Way, type Ways } from "./ways.ts";

/** The tree as opened, its pages of the layout read. */
export interface BesideTree { besides: readonly BesideReading[]; readings: Readings }

/** What is wrong with the index of that tree: it does not say what its readings are, or says it of other ones. */
export function treeProblem(index: DataIndex): string | null {
  const said = index.readings ?? [], has = Object.keys(index.ruwat);
  if (!said.length) return "the index names no reading";
  if (said.map((b) => b.id).sort().join() !== has.sort().join()) return `the index names ${said.map((b) => b.id).join()} and has ${has.join()}`;
  const odd = said.find((b) => b.of === b.id || rawiOf(b.id) !== b.of);
  return odd ? `${odd.id} is not a reading of ${odd.of}` : null;
}

/** The tree, asked for only when `load` is: once, and again after a failure. */
export function makeBeside(open: () => Promise<DataSource>, layout: string) {
  let tree: BesideTree | null = null, pending: Promise<BesideTree | null> | null = null, failed = false;
  return {
    get tree() { return tree; },
    get loading() { return pending !== null; },
    get failed() { return failed; },
    /** The tree, or null where it could not be had. */
    load(): Promise<BesideTree | null> {
      if (tree) return Promise.resolve(tree);
      if (!pending) {
        failed = false;
        pending = open().then(({ index, json }) => {
          const wrong = treeProblem(index);
          if (wrong) throw new Error(wrong);
          return (tree = { besides: index.readings!, readings: new Readings(index, layout, json) });
        }).catch((e) => { console.error(e); failed = true; return null; }).finally(() => { pending = null; });
      }
      return pending;
    },
  };
}

/** The reading kept as the last read, where `rawi` is on screen: `parked`, the one beside the twenty it is read in place of while
 *  that is not open, or itself. */
export const keptAs = (rawi: string, parked: string | null, open: (id: string) => boolean): string =>
  parked && !open(parked) && rawiOf(parked) === rawi ? parked : rawi;
/** What stays parked once `id` is read: nothing where that reading is open (the reader chose another) or `id` is another rāwī's. */
export const stillParked = (parked: string | null, id: string, open: (id: string) => boolean): string | null =>
  parked && !open(parked) && rawiOf(parked) === rawiOf(id) ? parked : null;

/** A reading beside the twenty as the app names it: its rāwī's entry (`of`, in the interface's language), each name followed
 *  by that of the ways. */
export function besideEntry(of: RawiEntry, b: BesideReading): RawiEntry {
  const with_ = (s: string) => `${s} · ${named(b.name)}`;
  return { ...of, id: b.id, en: with_(of.en), label: with_(of.label), full: with_(of.full), ar: `${of.ar} · ${b.name.ar}` };
}
/** The rāwī's own reading, named apart from another of his: by what it is read by. */
export function ownEntry(of: RawiEntry, b: BesideReading): RawiEntry {
  const with_ = (s: string) => `${s} · ${named(b.base)}`;
  return { ...of, en: with_(of.en), label: with_(of.label), full: with_(of.full), ar: `${of.ar} · ${b.base.ar}` };
}

/** At the head of the choices, for a rāwī who has other ways: the switch between his own reading and those; and under it,
 *  while one of those is read, the warning. `current`: the reading shown. */
export function tariqHtml(current: string, besides: readonly BesideReading[]): string {
  const of = rawiOf(current), others = besides.filter((b) => b.of === of);
  if (!others.length) return "";
  const button = (id: string, name: string) => `<button role="radio" data-tariq="${esc(id)}" aria-checked="${id === current}" tabindex="${id === current ? 0 : -1}"><span class="t">${esc(name)}</span></button>`;
  return `<div class="opt tariq"><div class="opt-h"><h4><span class="kl">${t("Ṭarīq")}</span></h4></div>` +
    `<div class="seg" role="radiogroup" aria-label="${t("Ṭarīq")}">${button(of, named(others[0].base))}${others.map((b) => button(b.id, named(b.name))).join("")}</div>` +
    (current !== of ? `<p class="trial">${t("Experimental and unfinished: do not learn or recite from it.")}</p>` : "") + `</div>`;
}

/** The line of a value kept out by the ways (src/settle.ts `apart`): `choices`, the set choices it is not read with, as the
 *  caller names them; `ways`, those that give the value; `list`, names joined in the interface's language. The first
 *  `NAMED` books are named. A book can give both values by two chains, so the line speaks of a way, not of a book. */
export function apartLine(choices: string, ways: readonly Way[], list: (names: string[]) => string): string {
  const books = booksOf(ways).map((b) => waySaid(b.name)), shown = books.slice(0, NAMED), more = books.length - shown.length;
  const why = t("No one way has this with {0}.", choices);
  if (!books.length) return why;
  return `${why} ${more ? t("It is in {0} and {1} more.", shown.join(t(", ")), more) : t("It is in {0}.", list(shown))}`;
}

/** How many books "Read so in" names before it is opened. */
const SHOWN = 2;
/** "Read so in …": `stand`, the ways that give all that is read (src/ways.ts `standing`), of `total`; by book, and opened
 *  each of its chains with its pages. */
export function readSoHtml(stand: readonly Way[], total: number, open: boolean, list: (names: string[]) => string): string {
  if (!stand.length) return "";
  const books = booksOf(stand), shown = books.slice(0, SHOWN).map((b) => `<b>${esc(waySaid(b.name))}</b>`), more = books.length - shown.length;
  const line = more ? t("Read so in {0} and {1} more ({2} of {3} ways)", shown.join(t(", ")), more, stand.length, total)
    : t("Read so in {0} ({1} of {2} ways)", list(shown), stand.length, total);
  const chains = books.map((b) => `<li><b>${esc(waySaid(b.name))}</b>` +
    b.ways.map((w) => `<span class="chain" dir="auto">${esc(chainSaid(w.via))}</span><span class="cites">${esc(saidCites(citeLine(w.cite)))}</span>`).join("") + `</li>`).join("");
  return `<details class="readso"${open ? " open" : ""}><summary>${line}</summary><ul>${chains}</ul></details>`;
}

/** Whose verses a ruling shows: the rāwī's own, for a reading beside the twenty as for his; null where the ruling is one of
 *  the options of its ways, whose values the verse of al-Shāṭibiyyah does not give (the pages are shown instead). `rule`: a
 *  category, or "farsh" for a word's; `slot`: the word, where the ruling is one word's. */
export function verseReader(rawi: string, ways: Ways | undefined, rule: string, slot?: string | null): string | null {
  const keys = new Set(ways?.over.flatMap((o) => [o.key, ...(o.also ?? [])]));
  const other = keys.has(rule) || (!!slot && (keys.has(`${rule}@${slot}`) || (rule === "farsh" && keys.has(`farsh:${slot}`))));
  return other ? null : rawiOf(rawi);
}
