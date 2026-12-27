/**
 * Stop data (engine/src/stops.rs writes it; docs/packs.md "Stop data" has the format): how a word is drawn when the
 * reader stops on it, and the next word as a fresh start. Loaded only when someone asks for a stop: the index
 * `stop/v{STOP_SCHEMA}/index.json`, then the bundle of the rāwī's page. Knows no qirāʾāt rule: the forms, their order,
 * labels and cites, and the word items are the engine's, put in place of the page pack's own items and resolved by
 * pack.ts as any page is.
 */
import { canonicalJSON, indices, resolve, type Choice, type IndexFile, type Pack, type PackItem } from "./pack.ts";
import type { PageView } from "./layout.ts";
import type { SideStore } from "./side_store.ts";

/** The option a stop only names, in the rule of the stopped word: the length of the madd before its last letter. A stop is
 *  drawn whatever its value is (engine/src/stops.rs `SAID`; its build reads the stops by each value). */
const SAID = "madd_arid";

/** The stop data's schema (engine/src/stops.rs `SCHEMA`): its own folder, `stop/v1/`, beside `pack/v5/`. */
export const STOP_SCHEMA = 1;
export const stopIndexPath = (schema: number = STOP_SCHEMA) => `stop/v${schema}/index.json`;

/** `stop/v1/index.json`: per bundle (`"{rawi}/pAAA-BBB"`, 8 pages as the packs) the file named by its sha256. `pack`:
 *  the pack schema the stops were made against. */
export interface StopIndex {
  schema: number;
  layout: string;
  pack: number;
  bundles: Record<string, IndexFile & { pages: [first: number, last: number] }>;
}
/** One stop: its forms in the engine's order (label, cites, {slot: item index}, or null where the engine refuses the
 *  form with the default choices), the default form's index, the choice keys the forms were read at the default of. */
export interface StopRow {
  f: [label: string | null, cites: string[], items: Record<string, number> | null][];
  d?: number;
  k?: number[];
  /** How the word's end is read at a stop, the writing being the same (a key of the bundle's `ends`): a word with one
   *  unnamed form (engine/src/stops.rs `End`). */
  e?: string;
  /** Per form of `f`, how the last letter is read (index into the bundle's `ways`), null where nothing is said of it. */
  w?: (number | null)[];
  /** Where the letter before the last is a badal with lengths to choose from (Warsh's): the option's key, and by each
   *  length the ways the end is then read (index into the bundle's `ways`), in place of `w`. */
  l?: [key: string, by: [length: string, ways: number][]];
  /** The ways to start on the next word, where they have names (label, cites, {slot: item index}): the first is the one
   *  the forms draw, with no items of its own; another's items go over the form's. */
  n?: [label: string, cites: string[], items: Record<string, number>][];
  /** By form, where the reader starts again elsewhere than at the next word: the word's slot, the rest of it where he
   *  starts inside it (else null), cites. The form then redraws no next word. */
  r?: ([slot: string, text: string | null, cites: string[]] | null)[];
  /** The option of the word that only a stop reads (the page has no key of it), with its values: each with its cites and
   *  the items it draws otherwise than the first, which the forms draw. One value: there is no choice on this word. */
  o?: [key: string, values: [wajh: string, cites: string[], items: Record<string, number>][]];
  /** The word has another reading that is read joined only (Warsh's ibdāl of araʾayta: engine/src/span.rs `read_at`): where the
   *  reader chose it the stop still has the word by the first, as the forms are read. */
  j?: true;
}
/** How a stop's last letter is read, the writing being the same (engine/src/ends.rs): the ways in the engine's order,
 *  the default first, each its end (sukūn, ishmām, rawm) and the length before it; those only the second madhhab of the
 *  pronoun's hāʾ allows; why there are no others (a key of the bundle's `why`); the pages. */
export type StopWaysRow = [ways: [end: string, length: string | null][], more: [end: string, length: string | null][], why: string | null, cites: string[]];
type Named = { ar?: string; en?: string };
export interface StopPage {
  base: string;
  stops: Record<string, StopRow>;
  /** The word before the page's first in its sūrah, and the stop on it as far as the page has it: the fresh start on the
   *  page's first word. */
  b?: [slot: string, row: StopRow];
  /** Two words near each other, and the words after the first up to the second that the stops on both, by their default
   *  forms, draw otherwise than either alone does. */
  m?: [first: string, second: string, items: Record<string, number>][];
}
export interface StopBundle {
  schema: number;
  rawi: string;
  layout: string;
  bundle: string;
  pack: number;
  labels: Record<string, { ar?: string; en?: string }>;
  /** The names of the rules on the items' words: {category: {wajh: name}}, for those the rāwī's catalogue has no key of. */
  rule_names?: Record<string, Record<string, Named>>;
  /** The names of the ways to start on a word (`n`). */
  starts?: Record<string, { ar?: string; en?: string }>;
  /** The names of the values of a row's `o`: {key: {wajh: name}}. */
  by_names?: Record<string, Record<string, Named>>;
  /** The card's words for each kind of word end (engine/src/stops.rs `End`) with the pages they rest on. */
  ends?: Record<string, { en: string; cites: string[] }>;
  items: Record<string, unknown>[];
  keys: [key: string, wujuh: string[]][];
  pages: Record<string, StopPage>;
  /** Of stop data built since 2026-12-22: the ways the rows' `w` name, their labels, and the words of each `why`. */
  ways?: StopWaysRow[];
  way_labels?: { ends: Record<string, Named>; lengths: Record<string, Named> };
  why?: Record<string, string>;
}

/** A word item from its delta (engine/src/stops.rs `Delta`): the page's own item with the delta's fields put in, a null
 *  field taken out. */
export function merged(base: PackItem, delta: Record<string, unknown>): PackItem {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(base)) if (!Object.hasOwn(delta, k)) out[k] = v;
  for (const [k, v] of Object.entries(delta)) if (v !== null) out[k] = v;
  return out as PackItem;
}

/** The first 16 hex digits of the sha256 of the pack page's view, canonical (engine/src/stops.rs `base_hash`). */
export async function baseHash(pack: Pack): Promise<string> {
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(canonicalJSON(pack.view)) as BufferSource);
  return Array.from(new Uint8Array(h).slice(0, 8), (b) => b.toString(16).padStart(2, "0")).join("");
}

/** A form of a stop as the card shows it. */
export interface StopForm {
  /** The form's index in the engine's order (the stop's `f`). */
  i: number;
  label: string | null;
  labels: { ar?: string; en?: string } | null;
  cites: string[];
  /** The engine refuses this form with the default choices (a taḥrīr row over the stop). */
  refused: boolean;
  isDefault: boolean;
}

/** The stop's forms, the default first, then the others in the engine's order. */
export function stopForms(b: StopBundle, row: StopRow): StopForm[] {
  const d = row.d ?? 0;
  const all = row.f.map(([label, cites, items], i) => ({ i, label, labels: label !== null ? b.labels[label] ?? null : null, cites, refused: items === null, isDefault: i === d }));
  return [all[d], ...all.filter((x) => x.i !== d)];
}

/** One end of a stop's last letter as the card lists it, with every length it is read with. */
export interface StopWay {
  end: string;
  labels: Named | null;
  lengths: { length: string; labels: Named | null }[];
  /** The first way of the engine's order. */
  isDefault: boolean;
  /** Only by the second madhhab of the pronoun's hāʾ. */
  second: boolean;
}

/** Which row of the bundle's `ways` the stop's form has, by the options the page is read with. */
export function waysAt(row: StopRow, form: number, choice: Choice = {}): number | null {
  const of = row.l?.[1].find(([length]) => Object.hasOwn(choice, row.l![0]) && choice[row.l![0]] === length);
  return of?.[1] ?? row.w?.[form] ?? null;
}

/** How the last letter of the stop's form is read, one entry per end, in the engine's order; null where the data says
 *  nothing of it. Nothing of it is drawn. */
export function stopWays(b: StopBundle, row: StopRow, form: number, choice: Choice = {}): { ways: StopWay[]; why: string | null; cites: string[] } | null {
  const at = waysAt(row, form, choice);
  const w = at === null || at === undefined ? undefined : b.ways?.[at];
  if (!w) return null;
  const [first, more, why, cites] = w;
  const out: StopWay[] = [];
  for (const [pairs, second] of [[first, false], [more, true]] as const)
    for (const [end, length] of pairs) {
      let e = out.find((x) => x.end === end && x.second === second);
      if (!e) out.push(e = { end, labels: b.way_labels?.ends[end] ?? null, lengths: [], isDefault: !out.length, second });
      if (length !== null) e.lengths.push({ length, labels: b.way_labels?.lengths[length] ?? null });
    }
  return { ways: out, why: why !== null ? b.why?.[why] ?? null : null, cites };
}

/** The ways to start on the next word, in the engine's order, the default first; empty where there is nothing to name. */
export function stopStarts(b: StopBundle, row: StopRow): StopForm[] {
  return (row.n ?? []).map(([label, cites], i) => ({ i, label, labels: b.starts?.[label] ?? null, cites, refused: false, isDefault: i === 0 }));
}

/** What the reader chose at the stops, by the key of a row's `o`: kept apart from the choice of the pages, which have no
 *  such key. */
export type AtStop = Readonly<Record<string, string>>;

/** The values of the word's own option at a stop, in the engine's order, the default first; empty where it has none. */
export function stopValues(b: StopBundle, row: StopRow): StopForm[] {
  const [key, values] = row.o ?? ["", []];
  return values.map(([label, cites], i) => ({ i, label, labels: b.by_names?.[key]?.[label] ?? null, cites, refused: false, isDefault: i === 0 }));
}

/** The value (its index in `o`) the reader's choice at the stops gives this word: the default where he chose none, or
 *  one the word does not have. */
export function chosenValue(row: StopRow | null, chosen: AtStop | undefined): number {
  if (!row?.o || !chosen || !Object.hasOwn(chosen, row.o[0])) return 0;
  return Math.max(0, row.o[1].findIndex((v) => v[0] === chosen[row.o![0]]));
}

/** The items a stop puts on the page: the form's, over them the ones of the word's own option (`o`) and of the way to
 *  start on the next word (`n`). Null where the form is refused. */
export function stopItems(row: StopRow, form: number, start = 0, value = 0): Record<string, number> | null {
  const its = row.f[form]?.[2];
  return its ? { ...its, ...row.o?.[1][value]?.[2], ...row.n?.[start]?.[2] } : null;
}

/** A word's item with the length the reader chose in its rule (`SAID`), and the bar of a rule that is not Ḥafṣ's, whose
 *  own the default is (engine/src/stops.rs `said`). */
function said(it: PackItem, value: string): PackItem {
  const rules = (it.rules ?? []) as { cat: string; slot?: string }[];
  const j = rules.findIndex((r) => r.cat === SAID && r.slot === undefined);
  if (j < 0) return it;
  const own = `${it.slot}#`, bar = own + j, bars = [...((it.bars ?? []) as string[])];
  const at = bars.findIndex((x) => x === bar || (x.startsWith(own) && +x.slice(own.length) > j));
  if (bars[at] !== bar) bars.splice(at < 0 ? bars.length : at, 0, bar);
  return { ...it, bars, rules: rules.map((r, k) => (k === j ? { ...r, wajh: value, differs: true } : r)) } as PackItem;
}
/** The length the reader chose for the stops, null where it is the default the forms were read at. */
function saidValue(pack: Pack, choice: Choice, b: StopBundle): string | null {
  const wujuh = b.keys.find((k) => k[0] === SAID)?.[1];
  const at = pack.keys.findIndex((k) => k[0] === SAID);
  const got = at >= 0 ? pack.keys[at][1][indices(pack, choice)[at]] : Object.hasOwn(choice, SAID) ? choice[SAID] : undefined;
  return wujuh && got !== undefined && got !== wujuh[0] && wujuh.includes(got) ? got : null;
}

/** The page's own item of a word, by its default, in place of one of the bundle's. */
const OWN = -1;
/** Whether the stop has its word by the word's first reading, the reader having chosen the one that is read joined only (`j`). */
function readFirst(pack: Pack, choice: Choice, row: StopRow, slot: string): boolean {
  const k = row.j ? pack.keys.findIndex((x) => x[0] === `farsh:${slot}`) : -1;
  return k >= 0 && indices(pack, choice)[k] !== 0;
}

/** Why the stop cannot be drawn for this choice: the keys (named as the pack or the stop names them) whose wajh is not
 *  the default the forms were read at. Empty: it can. `start`: the way to start on the next word (`n`). A key of the pack that a word the stop redraws depends on
 *  (`var`), and a key of the stop's own reading (`k`, e.g. the length of a madd before the stopped letter). `slot`, the stopped
 *  word: its joined-only reading (`j`) is no such key, and the word is then redrawn. */
export function stopBlockers(pack: Pack, choice: Choice, b: StopBundle, row: StopRow, start = 0, slot?: string): string[] {
  const ix = indices(pack, choice);
  const out = new Set<string>();
  const slots = new Set<string>();
  for (const f of row.f) for (const s of Object.keys(f[2] ?? {})) slots.add(s);
  for (const s of Object.keys(row.n?.[start]?.[2] ?? {})) slots.add(s);
  const first = slot !== undefined && readFirst(pack, choice, row, slot);
  if (first) slots.add(slot);
  for (const s of slots) {
    const v = pack.var[s];
    if (!v) continue;
    for (const d of v[0]) if (pack.keys[d][2] !== "w" && ix[d] !== 0 && !(first && pack.keys[d][0] === `farsh:${slot}`)) out.add(pack.keys[d][0]);
  }
  out.delete(SAID);
  const pos = new Map(pack.keys.map((k, i) => [k[0], i]));
  for (const k of row.k ?? []) {
    const [key, wujuh] = b.keys[k];
    if (key === SAID) continue;
    const at = pos.get(key);
    if (at !== undefined) { if (pack.keys[at][2] !== "w" && ix[at] !== 0) out.add(key); }
    else if (Object.hasOwn(choice, key) && choice[key] !== wujuh[0]) out.add(key);
  }
  return [...out];
}

/** The page view with the stop drawn: the stop's items (form `form`) put in place of the page pack's items of their
 *  slots, whatever the choice would have made of them, and the rest resolved under the choice (pack.ts `resolve`).
 *  Throws where the form is refused. `start`, `value`: as in `stopItems`. */
export function stoppedView(pack: Pack, choice: Choice, b: StopBundle, row: StopRow, form: number, start = 0, value = 0): PageView {
  const its = stopItems(row, form, start, value);
  if (!its) throw new Error("this stop form is not drawn with the default choices");
  return withItems(pack, choice, b, new Map(Object.entries(its)));
}
/** The page with these items of the bundle in place of the pack's own, the rest resolved under the choice. */
function withItems(pack: Pack, choice: Choice, b: StopBundle, over: ReadonlyMap<string, number>): PageView {
  const length = saidValue(pack, choice, b);
  const put = (it: PackItem) => { const n = over.get(it.slot!)!, x = n === OWN ? it : merged(it, b.items[n]); return length === null ? x : said(x, length); };
  const lines = pack.view.lines.map((ln) => !ln.items ? ln : { ...ln, items: ln.items.map((it) => (it.t === "word" && over.has(it.slot!) ? put(it) : it)) });
  const varLeft: Pack["var"] = {};
  for (const [s, v] of Object.entries(pack.var)) if (!over.has(s)) varLeft[s] = v;
  return resolve({ ...pack, view: { ...pack.view, lines }, var: varLeft }, choice);
}

/** A stop as it is drawn: its word, the word's row (null: read the same), and what is chosen of it (`stopItems`). */
export interface StopOn { slot: string; row: StopRow | null; form: number; start: number; value: number }
export interface Composed {
  view: PageView;
  /** The stops drawn, in reading order: of the ones wanted, those not in `left`. The word before the page may be the first. */
  on: StopOn[];
  /** The words they redraw. */
  slots: Set<string>;
  /** The stops not drawn, by word, with the reader's options that change them; none: too near `keep`. */
  left: Map<string, string[]>;
}

/**
 * The page with many stops drawn. A word is redrawn by the last stop before it, as a start, or by the next one, as a stop or
 * the word before one: by no other. Where both redraw it the bundle says how it is with the two (`m`), by their default
 * forms; with another form, or a stop asked for between the others, nothing says it, and then the one asked for (`keep`) is
 * drawn and the other left joined. engine/src/stops.rs `together` puts a page together the same way, and `mushaf build` reads
 * every page's stops from whole passages beside it.
 */
export function composed(pack: Pack, choice: Choice, b: StopBundle, page: StopPage, wanted: readonly StopOn[], keep?: string): Composed {
  const words = pack.view.lines.flatMap((l) => l.items ?? []).filter((it) => it.t === "word").map((it) => it.slot!);
  const place = new Map(words.map((s, i) => [s, i] as const)), left = new Map<string, string[]>();
  if (page.b) place.set(page.b[0], -1);
  let on = wanted.filter((x) => place.has(x.slot)).sort((x, y) => place.get(x.slot)! - place.get(y.slot)!);
  on = on.filter((x) => {
    const keys = x.row ? stopBlockers(pack, choice, b, x.row, x.start, x.slot) : [];
    const ok = !keys.length && (!x.row || stopItems(x.row, x.form, x.start, x.value) !== null);
    if (!ok) left.set(x.slot, keys);
    return ok;
  });
  const items = new Map(on.map((x) => {
    const own = x.row && readFirst(pack, choice, x.row, x.slot) ? { [x.slot]: OWN } : {};
    return [x.slot, { ...own, ...(x.row && stopItems(x.row, x.form, x.start, x.value)) } as Record<string, number>] as const;
  }));
  const plain = (x: StopOn) => x.form === (x.row?.d ?? 0) && !x.start && !x.value;
  for (;;) {
    const over = new Map<string, number>();
    let clash: StopOn | null = null, k = 0;
    for (const [i, s] of words.entries()) {
      while (k < on.length && place.get(on[k].slot)! < i) k++;
      const last = on[k - 1] as StopOn | undefined, next = on[k] as StopOn | undefined;
      const both = last && next && plain(last) && plain(next) ? page.m?.find((m) => m[0] === last.slot && m[1] === next.slot)?.[2][s] : undefined;
      const start = last && items.get(last.slot)![s], stop = next && items.get(next.slot)![s];
      if (both !== undefined) over.set(s, both);
      else if (start !== undefined && stop !== undefined) { clash = last!.slot === keep ? next! : last!; break; }
      else if ((start ?? stop) !== undefined) over.set(s, (start ?? stop)!);
    }
    if (!clash) return { view: withItems(pack, choice, b, over), on, slots: new Set(over.keys()), left };
    left.set(clash.slot, []);
    on = on.filter((x) => x !== clash);
  }
}

/** The slots a stop redraws, its own word first. */
export function stopSlots(row: StopRow, form: number, slot: string, start = 0): string[] {
  const s = Object.keys(stopItems(row, form, start) ?? {});
  return [slot, ...s.filter((x) => x !== slot)];
}

/** Where the stop data comes from: the site the packs come from, same origin. */
let base = "", local: ((base: string) => Promise<SideStore>) | null = null;
/** The folder of the layout read (src/edition.ts), "" for the default: its stop data is under it. */
export const useStopBase = (b: string) => { base = b; };
/** The app: each layout's stop data is in it, with what it fetched newer from its site (src/side_store.ts); all is read there. */
export const useStopStore = (open: typeof local) => { local = open; };

export type FetchJson = (path: string) => Promise<unknown>;
const fetchJson: FetchJson = async (path) => {
  const r = await fetch(`${base}/${path}`);
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
};

/** What a stop on a word is, as the card needs it. */
export type StopLookup =
  | { kind: "ok"; bundle: StopBundle; row: StopRow | null }
  | { kind: "unbuilt" | "stale" };   // no stop data for this rāwī's page; made against another build of the pack page

/** The stop data, fetched when first asked for and kept; a failed fetch is forgotten, so asking again tries again. */
export class StopData {
  private idx: Promise<StopIndex> | null = null;
  private files = new Map<string, Promise<StopBundle>>();
  private bases = new WeakMap<Pack, Promise<string>>();
  private readonly get: FetchJson;
  constructor(get: FetchJson = fetchJson) { this.get = get; }

  async index(): Promise<StopIndex> {
    if (local) return this.known = (await local(base)).index as StopIndex;
    if (!this.idx) {
      const p = this.get(stopIndexPath()).then((x) => {
        const i = x as StopIndex;
        if (i.schema !== STOP_SCHEMA) throw new Error(`stop data schema ${i.schema}, this reader reads ${STOP_SCHEMA}`);
        this.known = i;
        return i;
      });
      p.catch(() => { if (this.idx === p) this.idx = null; });
      this.idx = p;
    }
    return this.idx;
  }

  /** Whether the stop data has the rāwī's page: null until the index is in (`index()`), and while it cannot be had (the
   *  card then offers the stop, and a press says why it failed). */
  covers(rawi: string, page: number): boolean | null {
    if (!this.known) return null;
    return Object.entries(this.known.bundles).some(([k, e]) => k.startsWith(`${rawi}/`) && page >= e.pages[0] && page <= e.pages[1]);
  }
  private known: StopIndex | null = null;

  /** The stop on `slot` of the rāwī's page `pack`: its bundle and row (row null: the word is drawn the same at a stop). */
  async lookup(pack: Pack, slot: string): Promise<StopLookup> {
    const got = await this.page(pack);
    return got.kind === "ok" ? { kind: "ok", bundle: got.bundle, row: got.page.stops[slot] ?? null } : got;
  }
  /** The stops of the rāwī's page `pack`. */
  async page(pack: Pack): Promise<{ kind: "ok"; bundle: StopBundle; page: StopPage } | { kind: "unbuilt" | "stale" }> {
    if (!this.bases.has(pack)) this.bases.set(pack, baseHash(pack));
    if (local) return (await local(base)).page<StopBundle>(pack.rawi, pack.page, await this.bases.get(pack)!);
    const idx = await this.index();
    const at = Object.entries(idx.bundles).find(([k, e]) => k.startsWith(`${pack.rawi}/`) && pack.page >= e.pages[0] && pack.page <= e.pages[1]);
    if (!at) return { kind: "unbuilt" };
    const file = at[1].file;
    if (!this.files.has(file)) {
      const p = this.get(`stop/v${STOP_SCHEMA}/${file}`) as Promise<StopBundle>;
      p.catch(() => this.files.delete(file));
      this.files.set(file, p);
    }
    const b = await this.files.get(file)!;
    const pg = b.pages[String(pack.page)];
    if (!pg) return { kind: "unbuilt" };
    if (await this.bases.get(pack) !== pg.base) return { kind: "stale" };
    return { kind: "ok", bundle: b, page: pg };
  }
}
